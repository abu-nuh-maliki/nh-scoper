import unittest,tempfile,json,zipfile
from unittest.mock import patch
from pathlib import Path
import nh,collect,pipeline
from test_nh import p
from clean import extract
from checkpoint import save,read

class Pipeline(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        nh.CONFIG=self.root/"cfg"
        nh.main("setup",self.root)
        self.file=self.root/"input.json"
        save(self.file,dict(budget=4000,exclusions=["battery"]))
        self.id=nh.main("start",self.file)["active"]
        self.folder=self.root/self.id
    def test_benchmarks(self):
        for name,r,g,m,b,expected in read(Path(__file__).with_name("benchmarks.json")):
            with self.subTest(name=name):
                product=dict(p,name=name,ratings=[r]*9,grades=[g]*8,moq=m)
                self.assertEqual(nh.assess(product,dict(budget=b),{})["verdict"],expected)
    def test_collection(self):
        raw='<nav>noise</nav><div>AED 65</div><script type="application/ld+json">{"@type":"Offer","price":65}</script>'
        data=extract(raw)
        self.assertEqual(data["structured"][0]["price"],65)
        self.assertEqual(data["excerpt"],"AED 65")
        with self.assertRaises(ValueError): collect.validate("https://127.0.0.1")
        save(self.file,["https://example.org/item"]*2)
        with patch("collect.fetch",return_value=data) as fetch:
            nh.main("collect",self.id,self.file)
            self.assertEqual(nh.main("collect",self.id,self.file)["reused"],1)
            fetch.assert_called_once()
    def test_prepare(self):
        save(self.folder/"candidates.json",[dict(name="Soap",tags=["battery"],offers=[dict(price=2,currency="USD",aed_rate=3.67,quantity=1,unit="l")]),dict(name="SOAP!")])
        self.assertEqual(nh.main("prepare",self.id)["unique"],1)
        row=read(self.folder/"screened.json")[0]["records"][1]
        self.assertEqual(row["offers"][0]["aed_per_unit"],"0.007340")
        self.assertTrue(row["failures"])
        save(self.file,dict(decision="reject"))
        nh.main("put","feedback","SOAP",self.file)
        self.assertIn("soap",nh.main("list","rejected"))
    def test_reports(self):
        from openpyxl import load_workbook
        import pymupdf
        item=dict(p,sources=[dict(date="2025-02-01",claim="Fixture",url="https://example.org")],profile={"Risk":"=1+1"})
        save(self.folder/"products.json",[item,dict(p,name="Other",sources=["missing date"])])
        nh.main("report",self.id,"html,md,pdf,xlsx")
        self.assertEqual(read(self.folder/"results.json")[1]["verdict"],"Validate")
        with pymupdf.open(self.folder/"report.pdf") as pdf:
            text=" ".join(page.get_text() for page in pdf)
            self.assertIn("Fixture",text)
            self.assertIn("4500",text)
        book=load_workbook(self.folder/"report.xlsx")
        self.assertTrue(book.worksheets[3]._charts)
        self.assertFalse(any(c.data_type=="f" for sheet in book for row in sheet for c in row))
        nh.main("dossier",self.id,"html","Fixture")
        self.assertNotIn("Other",(self.folder/"dossier.html").read_text(encoding="utf8"))
        self.assertIn("Fixture",(self.folder/"report.md").read_text(encoding="utf8"))
if __name__=="__main__": unittest.main()
