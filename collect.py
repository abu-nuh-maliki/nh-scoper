"""Bounded, unauthenticated public retrieval for director-selected URLs."""
import urllib.request as req
from urllib.parse import urlsplit
from datetime import datetime,timezone
import socket,ipaddress
from clean import extract
import cache

class Direct(req.HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None

def validate(url):
    u=urlsplit(url)
    if u.scheme!="https" or not u.hostname or u.username is not None or u.port not in (None,443):
        raise ValueError("Expected public HTTPS URL")
    for addr in socket.getaddrinfo(u.hostname,443):
        if not ipaddress.ip_address(addr[4][0]).is_global:
            raise ValueError("Non-public address")

def fetch(url):
    validate(url)
    opener=req.build_opener(req.ProxyHandler({}),Direct())
    with opener.open(req.Request(url,headers={"User-Agent":"NHScoper/1.2"}),timeout=12) as r:
        if r.headers.get_content_type() not in ("text/html","text/plain","application/rss+xml","application/xml","text/xml","application/json","application/atom+xml"):
            raise ValueError("Unsupported content")
        raw=r.read(2000001)
        if len(raw)>2000000: raise ValueError("Oversize page")
        return extract(raw.decode(r.headers.get_content_charset() or "utf8","replace"))

def batch(urls,db,put,days):
    for url in dict.fromkeys(urls):
        import hashlib
        key=hashlib.sha256(url.encode()).hexdigest()
        item=cache.lookup(db,key,days)
        if item:
            yield dict(item,cached=True)
            continue
        item=dict(url=url,accessed=datetime.now(timezone.utc).isoformat(),cached=False)
        try:
            item.update(fetch(url))
            put("cache",key,item)
            db.commit()  # preserve successful fetches if a later URL stalls
        except (ValueError,OSError,LookupError,RecursionError) as exc:
            item["error"]=str(exc)
        yield item
