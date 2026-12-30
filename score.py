"""Separate opportunity, commercial constraints and confidence."""
from finance import finance, money
from filter import failures
from evidence import audit

WEIGHTS = [25,20,20,12,8,6,4,3,2]
CRITERIA = ("Profitability", "Capital efficiency", "Competition", "Demand",
            "Visual appeal", "Ease of education", "Sourcing", "Range", "Longevity")


def score(values,weights):
    if len(values)!=len(weights) or any(type(v) not in (int,float) or not 0<=v<=10 for v in values):
        raise ValueError("Invalid ratings")
    return round(sum(v*w for v,w in zip(values,weights))/10,2)


def assess(p,b,rejected):
    points = score(p["ratings"],WEIGHTS)
    reasons = failures(p,b,rejected)
    gaps, grades = audit(p)
    moq = p.get("moq")
    if moq is not None and (type(moq) is not int or moq < 1):
        raise ValueError("Invalid MOQ")
    models, issues, viable, profitable = {}, {}, [], []
    for name,channel in p["channels"].items():
        try:
            models[name] = {k:finance(channel[k], b.get("target"), channel.get("volume"))
                            for k in ("low","central","high")}
        except (ValueError, TypeError, KeyError, ArithmeticError) as err:
            gaps.append(f"{name} incomplete scenario: {err}")
            continue
        c=models[name]["central"]
        why=[]
        if c["capital"]>money(b["budget"]):
            why.append("Above budget")
        if c["order"]>=500 or (moq and c["order"]<moq):
            why.append("Pilot quantity outside limits")
        price=money(channel.get("retail") or p.get("retail") or c["price"])
        if price<money(b.get("min_price",0)) or ("max_price" in b and price>money(b["max_price"])):
            why.append("Outside retail range")
        if price<c["price"]:
            why.append("Check retail and net receipts")
        if c["contribution"]<=0:
            why.append("Non-positive contribution")
        if not why:
            viable.append(name)
            if c["forecast"] is None:
                why.append("Monthly sales unverified")
            elif c["forecast"]<=0:
                why.append("No operating profit at expected sales")
            else:
                profitable.append(name)
        issues[name]=why
    if not profitable:
        gaps.append("No evidenced profitable central route within constraints")
    if models and len(models)==len(p["channels"]):
        for reason in ("Above budget","Outside retail range"):
            if all(reason in x for x in issues.values()):
                reasons.append(reason)
        if all(max(m[k]["contribution"] for k in m)<=0 for m in models.values()):
            reasons.append("No positive unit contribution")
    grade=max(grades.values())
    verdict="Monitor"
    if reasons or points<60:
        verdict="Reject"
    elif viable and points>=70 and grade<="C":
        verdict="Validate"
        if points>=80 and grade<="B" and not gaps and not p.get("unknowns"):
            verdict="Pursue"
    return dict(name=p["name"],score=points,confidence=grade,grades=grades,
                defence=score(p["defence"],[25,25,20,15,15]),verdict=verdict,
                reasons=list(dict.fromkeys(reasons)),models=models,channel_issues=issues,
                profitable=profitable,evidence_gaps=gaps)
