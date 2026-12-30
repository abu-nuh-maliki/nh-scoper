import tempfile,unittest,json
from pathlib import Path
import nh
from evidence import AREAS

s=dict(price=70,factory=20,packaging=3,freight=2,duty=1,tax=0,storage=1,delivery=5,commission=3,payment=1,acquisition=3,returns=1,fixed=3000,setup=500,registration=200,working=300,order=100)
p=dict(name="Fixture",ratings=[8]*9,defence=[5]*5,grades=list("BBBBBBBB"),moq=100,failures=[],reviewed=True,uae_queries={"en":"item UAE","ar":"منتج الإمارات"},cost_basis="Fixture",critique="Fixture review",sources=[dict(date="2025-02-01",areas=list(AREAS),claim="Fixture",url=u) for u in ("https://example.org","https://example.net")],unknowns=[],channels={"direct":dict(volume=250,low=s,central=s,high=s)})
class Test(unittest.TestCase):
    def test_money(self):
        r=nh.finance(s,5000)
        self.assertEqual((r["break_even"],r["capital"],r["target_units"],r["rows"][2]["profit"]),(100,3600,267,4500))
        self.assertIsNone(nh.finance(dict(s,price=1),None)["break_even"])
        with self.assertRaises(ValueError): nh.finance(dict(s,tax=-1),None)
    def test_rules(self):
        for changes,expected in [({},"Pursue"),({"moq":500},"Reject"),({"moq":None},"Validate"),({"channels":{}},"Monitor"),({"grades":"BBBBBBBD"},"Monitor"),({"reviewed":False},"Validate")]:
            self.assertEqual(nh.assess(dict(p,**changes),{"budget":4000},{})["verdict"],expected)
        self.assertEqual(nh.assess(p,{"budget":3000},{})["verdict"],"Reject")
    def test_resume(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            nh.CONFIG=root/"location"
            nh.main("setup",d)
            brief=root/"brief.json"
            nh.save(brief,{"budget":4000})
            run=nh.main("start",brief)["active"]
            with self.assertRaises(ValueError): nh.main("start",brief)
            nh.main("log",run,"one",brief)
            self.assertEqual(nh.main("status")["last"],"one")
            nh.save(root/run/"products.json",[p]+[dict(p,name="Other "+str(i),ratings=[7]*9) for i in range(5)])
            self.assertEqual(len(nh.main("analyse",run)),5)
            nh.main("put","rejected","Fixture",brief)
            self.assertNotIn("Fixture",[r[0] for r in nh.main("analyse",run)])
            self.assertIsNone(nh.main("finish",run)["active"])
if __name__=="__main__": unittest.main()
