"""Apply only confirmed disqualifiers. Keep unknowns for review."""
import re, unicodedata

def key(s):
    return " ".join(re.findall(r"\w+",unicodedata.normalize("NFKC",s).casefold().replace("_"," ")))

def failures(p,b,rejected):
    reasons=list(p.get("failures",[]))
    names={key(n) for n in [p["name"],*p.get("aliases",[])]}
    if names.intersection(map(key,rejected)):
        reasons.append("Previously rejected")
    tags={key(t) for t in p.get("tags",[])}|names
    for term in b.get("exclusions",[]):
        if key(term) and any(" "+key(term)+" " in " "+t+" " for t in tags):
            reasons.append("Excluded: "+term)
    if p.get("moq") is not None and p["moq"]>=500:
        reasons.append("MOQ")
    if p.get("investment") is not None and p["investment"]>b["budget"]:
        reasons.append("Above budget")
    price=p.get("retail")
    if price is not None and not b.get("min_price",0)<=price<=b.get("max_price",float("inf")):
        reasons.append("Outside retail range")
    return list(dict.fromkeys(reasons))
