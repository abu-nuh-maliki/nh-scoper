"""Bounded, unauthenticated public retrieval for director-selected URLs."""
import urllib.request as req
from urllib.parse import urlsplit
from datetime import datetime,timezone
import socket,ipaddress
from clean import extract
import cache, throttle, uuid
from pathlib import Path
from urllib.error import HTTPError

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
    with opener.open(req.Request(url,headers={"User-Agent":"NHScoper/1.2.1"}),timeout=12) as r:
        if r.headers.get_content_type() not in ("text/html","text/plain","application/rss+xml","application/xml","text/xml","application/json","application/atom+xml"):
            raise ValueError("Unsupported content")
        raw=r.read(2000001)
        if len(raw)>2000000: raise ValueError("Oversize page")
        return extract(raw.decode(r.headers.get_content_charset() or "utf8","replace"))

def batch(urls,db,put,days):
    path=Path(db.execute("PRAGMA database_list").fetchone()[2]).with_name(".nh-rate.sqlite")
    db.commit()  # never hold research database locks during queue waits
    for url in dict.fromkeys(urls):
        import hashlib
        key=hashlib.sha256(url.encode()).hexdigest()
        item=cache.lookup(db,key,days)
        if item:
            yield dict(item,cached=True)
            continue
        item=dict(url=url,accessed=datetime.now(timezone.utc).isoformat(),cached=False)
        ticket=uuid.uuid4().hex
        limited=None
        state,delay=throttle.acquire(path,"WebFetch",ticket,url)
        if state!="ready":
            item.update(error="Deferred: "+state,retry_after=delay,deferred=True)
            yield item
            continue
        try:
            item.update(fetch(url))
            put("cache",key,item)
            db.commit()  # preserve successful fetches if a later URL stalls
        except HTTPError as exc:
            item.update(error=str(exc),status=exc.code)
            if exc.code==429:
                limited=(exc.headers or {}).get("Retry-After") or "60"
                item["deferred"]=True
            exc.close()
        except (ValueError,OSError,LookupError,RecursionError) as exc:
            item["error"]=str(exc)
        finally:
            _,delay=throttle.admit(path,"WebFetch",ticket,url,complete=True,limited=limited)
            if limited is not None:
                item["retry_after"]=delay
        yield item
