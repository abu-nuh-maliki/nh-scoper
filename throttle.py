"""Shared admission control for NH research. Only timing and opaque request IDs persist."""
from contextlib import closing
from datetime import timezone
from email.utils import parsedate_to_datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import sys
import time
from urllib.parse import urlsplit

TOOLS = {"WebFetch": (3.0, 8.0), "WebSearch": (1.5, 0)}
LEASE = 55
QUEUE_WAIT = 22


def retry_delay(value, now):
    raw = str(value or "").strip()
    if raw.isdecimal() and len(raw) < 12:
        return max(1, int(raw))
    try:
        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return max(1, math.ceil(dt.timestamp() - now))
    except (TypeError, ValueError, OverflowError, OSError):
        return 60


def limit_header(message):
    # WebFetch can return a successful tool result containing an HTTP failure.
    # Inspect the error header only. Page text mentioning 429 is not an error.
    if isinstance(message, dict):
        message = message.get("result") or message.get("error") or message.get("content") or ""
    if isinstance(message, list) and message:
        piece = message[0]
        message = piece.get("text", "") if isinstance(piece, dict) else piece
    text = str(message).strip()[:800]
    if not re.match(r"(?i)^(?:the server returned |api error:\s*|error:\s*|request failed with status code )?(?:http(?: error)?\s*)?429\b|^too many requests\b", text):
        return None
    after = re.search(r"(?im)^retry-after:\s*([^\r\n]+)", text)
    return after[1].strip() if after else "60"


def digest(value):
    return hashlib.sha256(value.encode("utf8")).hexdigest()


def scope(url):
    return digest((urlsplit(url).hostname or "").lower().removeprefix("www."))


def admit(path, tool, ticket, url="", *, complete=False, limited=None, now=None):
    """Atomic check. Return state and seconds. Never sleep under a write lock."""
    with closing(sqlite3.connect(path, timeout=3)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS clock(k TEXT PRIMARY KEY,t REAL)")
        db.execute("BEGIN IMMEDIATE")
        if now is None:
            now = time.time()

        def read(k):
            row = db.execute("SELECT t FROM clock WHERE k=?", (k,)).fetchone()
            return row[0] if row else 0

        def write(k, v):
            db.execute("INSERT OR REPLACE INTO clock VALUES(?,?)", (k,v))

        gap, host_gap = TOOLS[tool]
        host = "host:" + scope(url)
        lease = tool + ":lease:" + digest(ticket)
        pause = tool + ":pause"
        if complete:
            db.execute("DELETE FROM clock WHERE k=?", (lease,))
            if limited is not None:
                count = read(tool+":count")+1
                write(tool+":count",count)
                backoff = 60 if now-read(tool+":last") > 600 else min(600,2*read(tool+":backoff"))
                backoff = max(60,backoff)
                write(tool+":backoff",backoff)
                write(tool+":last",now)
                # Honour explicit headers even when longer than the adaptive backoff.
                until = max(read(pause), now+max(retry_delay(limited,now),backoff))
                write(pause,until)
                if url:
                    write(host, max(read(host),until))
                return "paused",math.ceil(until-now)
            return "done",0
        stop = max(read(pause),read(host) if url else 0)
        if stop>now and (read(pause)>now or stop-now>host_gap):
            return "paused",math.ceil(stop-now)
        db.execute("DELETE FROM clock WHERE (k LIKE '%:lease:%' OR k LIKE 'host:%') AND t<=?",(now,))
        busy = db.execute("SELECT MAX(t) FROM clock WHERE k LIKE ?", (tool+":lease:%",)).fetchone()[0]
        if busy:
            return "wait",min(0.6,busy-now)
        delay = max(stop,read(tool+":next"))-now
        if delay>0:
            return "wait",delay
        write(lease,now+LEASE)
        write(tool+":next",now+gap)
        if url:
            write(host,now+host_gap)
        return "ready",0


def acquire(path,tool,ticket,url=""):
    end = time.monotonic()+QUEUE_WAIT
    while True:
        state,delay=admit(path,tool,ticket,url)
        if state!="wait":
            return state,delay
        remaining=end-time.monotonic()
        if remaining<=0:
            return "busy",max(1,math.ceil(delay))
        time.sleep(min(delay,remaining))


def status(path):
    if not path.exists():
        return {}
    with closing(sqlite3.connect(path)) as db:
        values=dict(db.execute("SELECT k,t FROM clock"))
    return {t:dict(responses_429=int(values.get(t+":count",0)),
                   pause_seconds=max(0,math.ceil(values.get(t+":pause",0)-time.time())))
            for t in TOOLS}


def hook(event, path=None):
    tool=event.get("tool_name")
    if tool not in TOOLS or not str(event.get("agent_type","")).startswith("nh-scoper:"):
        return
    if path is None:
        config=Path(os.environ.get("NH_CONFIG",Path.home()/".nh-scoper-location"))
        root=Path(config.read_text(encoding="utf8")) if config.exists() else Path.home()
        path=root/".nh-rate.sqlite"
    ticket=event.get("tool_use_id") or event.get("agent_id") or event.get("session_id","single")
    url=event.get("tool_input",{}).get("url","") if tool=="WebFetch" else ""
    name=event["hook_event_name"]
    if name=="PreToolUse":
        state,delay=acquire(path,tool,ticket,url)
        if state!="ready":
            return {"hookSpecificOutput":{"hookEventName":name,"permissionDecision":"deny",
                    "permissionDecisionReason":f"NH {tool} queue {state}. Defer for at least {delay}s. Return pending work to director. Do not immediately retry or change tools to bypass this limit."}}
    else:
        raw=event.get("error") or event.get("tool_response")
        admit(path,tool,ticket,url,complete=True,limited=limit_header(raw))


if __name__=="__main__":
    event=json.load(sys.stdin.buffer)
    try:
        response=hook(event)
    except (OSError,ValueError,sqlite3.Error) as exc:
        print("NH pacing unavailable. Defer this request: "+str(exc),file=sys.stderr)
        sys.exit(2 if event.get("hook_event_name")=="PreToolUse" else 1)
    if response:
        print(json.dumps(response))
