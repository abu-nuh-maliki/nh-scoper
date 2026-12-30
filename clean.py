from html.parser import HTMLParser
import json,re

class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts=[]
        self.hidden=0
        self.schema=[]
        self.ld=None

    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag in ("script","style","nav","footer","noscript","svg"):
            self.hidden+=1
        if tag=="script" and a.get("type")=="application/ld+json":
            self.ld=[]
        if tag=="meta" and a.get("property","").startswith(("og:","product:")):
            self.parts.append(a.get("content") or "")

    def handle_data(self,data):
        if self.ld is not None:
            self.ld.append(data)
        elif not self.hidden:
            self.parts.append(data)

    def handle_endtag(self,tag):
        if tag=="script" and self.ld is not None:
            try:
                self.schema.append(json.loads("".join(self.ld)))
            except ValueError:
                pass
            self.ld=None
        if tag in ("script","style","nav","footer","noscript","svg"):
            self.hidden=max(0,self.hidden-1)

def extract(raw):
    page=Page()
    page.feed(raw)
    page.close()
    products=[]
    def visit(x):
        if isinstance(x,list):
            for item in x: visit(item)
        elif isinstance(x,dict):
            if x.get("@type") in ("Product","Offer","AggregateOffer"):
                products.append({k:x[k] for k in ("name","sku","price","lowPrice","highPrice","priceCurrency","availability","url") if k in x})
            for item in x.values(): visit(item)
    visit(page.schema)
    text=" ".join(" ".join(page.parts).split())
    return dict(excerpt=text[:3000],truncated=len(text)>3000,structured=products[:30],
                prices=re.findall(r"(?:AED|USD|EUR|GBP|[$£€])\s*[0-9][0-9,.]*",text)[:20])
