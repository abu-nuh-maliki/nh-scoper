"""Regression checks for the actual Natural Home brief, offline only."""
from pathlib import Path
import json,tempfile,unittest
from unittest.mock import patch
import nh
from checkpoint import read,save
from test_nh import p,s
from operations import routing
from filter import failures
from report import sections
from clean import extract
from score import assess
import collect

ROOT=Path(__file__).parent

class Contract(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        nh.CONFIG=self.root/"cfg"
        nh.main("setup",self.root)
        self.src=self.root/"test input.json"
        save(self.src,dict(budget=4000))
        self.run_id=nh.main("start",self.src)["active"]
        self.folder=self.root/self.run_id

    def decision(self, **updates):
        return assess(dict(p,**updates),dict(budget=4000),{})

    def test_no_profit_no_pursue(self):
        for n in (None,0,99,100):
            r=self.decision(channels={"shop":dict(p["channels"]["direct"],volume=n)})
            self.assertNotEqual(r["verdict"],"Pursue")
            self.assertFalse(r["profitable"])
        self.assertEqual(self.decision()["verdict"],"Pursue")

    def test_coverage(self):
        for args in [dict(uae_queries={"en":"UAE"}),dict(sources=p["sources"][:1]),
                     dict(sources=[dict(x,areas=["traction"]) for x in p["sources"]]),
                     dict(critique=""),dict(reviewed=False),dict(cost_basis=""),
                     dict(sources=[dict(x,origin="same") for x in p["sources"]]),
                     dict(sources=[dict(x,date="2099-01-01") for x in p["sources"]])]:
            self.assertNotEqual(self.decision(**args)["verdict"],"Pursue")
        self.assertEqual(self.decision(sources=[])["confidence"],"E")

    def test_quantity_and_channel(self):
        for n in (99,500,501):
            direct=dict(p["channels"]["direct"],central=dict(s,order=n,factory=0,packaging=0,freight=0,duty=0))
            self.assertNotEqual(self.decision(channels={"shop":direct})["verdict"],"Pursue")
        def broken(amount):
            return dict(p["channels"]["direct"],central=dict(s,factory=amount))
        r=self.decision(channels={"bad":broken(None),"direct":p["channels"]["direct"]})
        self.assertEqual(r["verdict"],"Validate")
        self.assertTrue(r["evidence_gaps"])
        self.assertEqual(self.decision(channels={"shop":broken(40)})["verdict"],"Reject")

    def test_report_limit(self):
        unknown=self.decision(channels={"shop":dict(p["channels"]["direct"],volume=None)})
        rows=next(sections([(p,unknown)]*7))[2]
        self.assertEqual(len(rows),5)
        self.assertIsNone(rows[0][4])
        self.assertIn("No qualifying",next(sections([]))[2][0][0])

    def test_duplicate(self):
        save(self.folder/"products.json",[p,dict(p,name="Renamed",aliases=["Fixture"])])
        with self.assertRaisesRegex(ValueError,"duplicate"):
            nh.main("analyse",self.run_id)

    def test_filters(self):
        self.assertTrue(failures(dict(p,name="Super Stain Remover"),{"exclusions":["stain remover"]},{}))
        self.assertTrue(failures(dict(p,aliases=["X-101"]),{},["x 101"]))
        self.assertFalse(failures(p,dict(exclusions=[]),{}))

    def test_persistence(self):
        save(self.src,dict(agent="critic",model="opus",queries=["a"],tokens=500))
        for _ in range(2): nh.main("log",self.run_id,"research",self.src)
        self.assertEqual(nh.main("resume")["completed"],["research","research-2"])
        info=nh.main("audit",self.run_id)
        self.assertEqual((info["queries"],info["measured_tokens"]),(2,1000))
        self.assertTrue(nh.main("doctor")["configured"])
        with self.assertRaises(ValueError): nh.main("setup",self.root/"other")
        nh.main("finish",self.run_id)
        self.assertEqual(nh.main("list","runs")[self.run_id]["status"],"finished")
        self.assertIsNone(nh.main("resume")["active"])

    def test_presets(self):
        nh.main("finish",self.run_id)
        save(self.src,{"Pilot":{"budget":1500,"mode":"Economy"}})
        nh.main("put","preferences","presets",self.src)
        save(self.src,dict(preset="Pilot",exclusions=[]))
        next_id=nh.main("start",self.src)["active"]
        brief=read(self.root/next_id/"brief.json")
        self.assertEqual((brief["budget"],brief["exclusions"],brief["routing"]["critic"]),(1500,[],"sonnet"))
        self.assertEqual(len(nh.main("defaults")["exclusions"]),20)
        self.assertEqual(read(self.folder/"brief.json")["mode"],"standard")

    def test_agents_and_skills(self):
        self.assertEqual(len(list(ROOT.glob("skills/*/SKILL.md"))),18)
        for path in ROOT.glob("skills/*/SKILL.md"):
            data=path.read_text(encoding="utf8")
            self.assertIn("disable-model-invocation: true",data)
            self.assertIn("${CLAUDE_PLUGIN_ROOT}",data)
        for mode in ("economy","standard","deep"):
            self.assertEqual(set(routing(mode)),{x.stem for x in ROOT.glob("agents/*.md")})
        for role,model in routing("standard").items():
            data=(ROOT/"agents"/(role+".md")).read_text(encoding="utf8")
            self.assertTrue(data.split("---",2)[2].strip().startswith("You are a specialist"))
            self.assertIn("model: "+model,data)
            if role=="critic": self.assertIn("tools: WebSearch, WebFetch",data)

    def test_fresh_collection_and_errors(self):
        save(self.src,["https://example.net","https://example.org"])
        with patch("collect.fetch",side_effect=[OSError("Blocked"),extract("AED 20"),extract("AED 25"),extract("AED 30")]):
            first=nh.main("collect",self.run_id,self.src)
            second=nh.main("collect",self.run_id,self.src,0)
        self.assertEqual(first["errors"],1)
        self.assertEqual(second["reused"],0)
        self.assertNotEqual(first["batch"],second["batch"])
        self.assertEqual(read(self.folder/first["batch"])[1]["prices"],["AED 20"])

    def test_feedback(self):
        save(self.src,{"decision":"reject"})
        nh.main("put","feedback","Alpha",self.src)
        self.assertTrue(nh.main("list","rejected"))
        nh.main("clear","ALPHA")
        self.assertFalse(nh.main("list","rejected"))
        self.assertFalse(nh.main("review")["weights_changed"])

    def test_screen_to_rank(self):
        save(self.folder/"candidates.json",[dict(name="Fixture",aliases=["Old title"])])
        nh.main("prepare",self.run_id)
        save(self.folder/"products.json",[p])
        nh.main("put","rejected","OLD title",self.src)
        self.assertFalse(nh.main("analyse",self.run_id))
        nh.main("clear","Old title")
        self.assertEqual(nh.main("analyse",self.run_id)[0][2],"Pursue")

    def test_recalculate(self):
        save(self.folder/"products.json",[p])
        nh.main("report",self.run_id,"md")
        first=read(self.folder/"results.json")[0]
        self.assertEqual(first["verdict"],"Pursue")
        changed=dict(s,acquisition=30)
        save(self.folder/"products.json",[dict(p,channels={"direct":dict(low=changed,central=changed,high=changed,volume=250)})])
        nh.main("report",self.run_id,"md")
        self.assertNotIn("Pursue",(self.folder/"report.md").read_text(encoding="utf8"))
        self.assertEqual(len(list(self.folder.glob("report*.md"))),1)
