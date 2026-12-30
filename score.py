from finance import finance,money
from filter import failures
WEIGHTS = [25,20,20,12,8,6,4,3,2]

def score(values,weights):
    if len(values)!=len(weights) or any(type(v) not in (int,float) or not 0<=v<=10 for v in values):
        raise ValueError("Invalid ratings")
    return round(sum(v*w for v,w in zip(values,weights))/10,2)

def assess(p,b,rejected):
    points = score(p["ratings"],WEIGHTS)
    reasons = failures(p,b,rejected)
    moq = p["moq"]
    models = {}
    viable = False
    for name,channel in p["channels"].items():
        models[name]={k:finance(channel[k],b.get("target")) for k in ("low","central","high")}
        central = models[name]["central"]
        if central["capital"]<=money(b["budget"]) and central["contribution"]>0 and 0<channel["central"]["order"]<500 and (moq is None or channel["central"]["order"]>=moq):
            viable=True
    if models and all(m["central"]["contribution"]<=0 and m["high"]["contribution"]<=0 for m in models.values()):
        reasons.append("No positive unit contribution")
    if models and all(m["central"]["capital"]>money(b["budget"]) for m in models.values()):
        reasons.append("Above budget")
    grades=p["grades"]
    if len(grades)!=8 or any(g not in list("ABCDE") for g in grades):
        raise ValueError("Eight grades A-E required")
    grade=max(grades)
    if not p.get("sources"): grade="E"
    verdict="Monitor"
    if reasons or points<60:
        verdict="Reject"
    elif viable and points>=70 and grade<="C":
        verdict="Validate"
        if points>=80 and grade<="B" and moq is not None and p.get("reviewed") and p.get("sources") and not p.get("unknowns"):
            verdict="Pursue"
    return dict(name=p["name"],score=points,confidence=grade,defence=score(p["defence"],[25,25,20,15,15]),
                verdict=verdict,reasons=reasons,models=models)
