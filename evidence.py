from datetime import date
from urllib.parse import urlsplit

def check(p):
    issues=[]
    if not p.get("sources"): issues.append("No evidence")
    for s in p.get("sources",[]):
        try:
            u=urlsplit(s["url"])
            if not u.hostname or u.scheme not in ("http","https") or date.fromisoformat(s["date"])>date.today() or not s["claim"].strip():
                raise ValueError()
        except (ValueError,KeyError,TypeError,AttributeError):
            issues.append("Incomplete URL, access date or claim")
    if p.get("moq") is None: issues.append("MOQ unknown")
    if not p.get("channels"): issues.append("Financial inputs incomplete")
    return list(dict.fromkeys(issues))
