"""Offline simulation of Claude Code hooks and direct Python collection."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
import collect
from database import records
import throttle


class Pacing(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.path=self.root/".nh-rate.sqlite"
        self.url="https://example.org/test"
        self.event=dict(tool_name="WebFetch",agent_type="nh-scoper:verify",tool_use_id="a",
                        tool_input={"url":self.url},hook_event_name="PreToolUse")

    def test_replay_tool_result(self):
        self.assertIsNone(throttle.hook(self.event,self.path))
        result="The server returned HTTP 429 Too Many Requests.\nRetry-After: 60\n\nThe response body was not returned."
        throttle.hook(dict(self.event,hook_event_name="PostToolUse",tool_response=dict(result=result)),self.path)
        decision=throttle.hook(dict(self.event,agent_type="nh-scoper:critic",tool_use_id="b",
                                    tool_input={"url":"https://another.example/test"}),self.path)
        self.assertEqual(decision["hookSpecificOutput"]["permissionDecision"],"deny")
        self.assertEqual(throttle.status(self.path)["WebFetch"]["responses_429"],1)

    def test_lease_spacing_and_expiry(self):
        def attempt(t,url=self.url,**opts):
            return throttle.admit(self.path,"WebFetch","a",url,now=t,**opts)
        self.assertEqual(attempt(1000)[0],"ready")
        self.assertEqual(attempt(1010)[0],"wait")
        attempt(1011,complete=True)
        self.assertEqual(attempt(1012)[0],"ready")
        attempt(1013,complete=True)
        self.assertEqual(attempt(1014,"https://other.example"),("wait",1))
        self.assertEqual(attempt(1015),("wait",5))
        self.assertEqual(attempt(1020)[0],"ready")
        self.assertEqual(attempt(1080)[0],"ready")

    def test_long_header_and_backoff(self):
        def fail(t,value):
            return throttle.admit(self.path,"WebSearch",str(t),now=t,complete=True,limited=value)
        self.assertEqual(fail(1000,"3"),("paused",60))
        self.assertEqual(fail(1060,"60"),("paused",120))
        self.assertEqual(fail(1180,"1200"),("paused",1200))
        self.assertEqual(throttle.retry_delay("Thu, 01 Jan 1970 00:20:00 GMT",1000),200)
        self.assertEqual(throttle.retry_delay("invalid",1000),60)
        self.assertIsNone(throttle.limit_header("A document on HTTP 429 errors"))

    def test_unrelated_session_untouched(self):
        self.assertIsNone(throttle.hook(dict(self.event,agent_type="another:verify"),self.path))
        self.assertFalse(self.path.exists())

    def test_collector_defers_and_shares_pause(self):
        with records(self.root) as (db,get,put):
            with patch("collect.fetch",side_effect=HTTPError(self.url,429,"Too Many Requests",{"Retry-After":"90"},None)) as fetch:
                data=list(collect.batch([self.url,"https://different.example"],db,put,7))
                fetch.assert_called_once()
                self.assertTrue(all(x["deferred"] for x in data))
                self.assertEqual(data[0]["retry_after"],90)
                self.assertFalse(get("cache"))
                self.assertTrue(throttle.hook(self.event,self.path))

    def test_subprocess_failure_hook(self):
        cfg=self.root/"location"
        cfg.write_text(str(self.root),encoding="utf8")
        def invoke(event):
            result=subprocess.run([sys.executable,"-I","-S",str(Path(throttle.__file__))],
                input=json.dumps(event),text=True,env=dict(os.environ,NH_CONFIG=str(cfg)),
                capture_output=True,check=True)
            return result.stdout
        self.assertEqual(invoke(self.event),"")
        invoke(dict(self.event,hook_event_name="PostToolUseFailure",error="HTTP Error 429: Too Many Requests"))
        self.assertIn("deny",invoke(self.event))
