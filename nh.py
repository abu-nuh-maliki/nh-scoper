"""Natural Home Intelligence local engine. Python 3.10+."""
import sys, sqlite3, json, os, math, time, uuid
from contextlib import closing
from pathlib import Path
from decimal import Decimal as D, ROUND_CEILING
from datetime import datetime, timezone
from importlib.util import find_spec

CONFIG = Path(os.environ.get("NH_CONFIG", Path.home()/".nh-scoper-location"))
VOLUMES = [50,100,250,500,1000,2500]
WEIGHTS = [25,20,20,12,8,6,4,3,2]

def money(x):
    v = D(str(x))
    if not v.is_finite() or v < 0:
        raise ValueError("Expected non-negative finite amount")
    return v

def finance(s, target):
    def total(keys):
        return sum(money(s[k]) for k in keys.split())
    price = money(s["price"])
    if not price:
        raise ValueError("Zero revenue")
    landed = total("factory packaging freight duty tax")
    margin = price-landed
    contribution = margin-total("storage delivery commission payment acquisition returns")
    fixed = money(s["fixed"])
    launch = total("setup registration working") + landed*money(s["order"])
    def needed(amount):
        if contribution>0:
            return int(((fixed+amount)/contribution).to_integral_value(rounding=ROUND_CEILING))
    rows = []
    for n in VOLUMES:
        profit = contribution*n-fixed
        rows.append(dict(units=n,revenue=n*price,profit=profit,
                         payback_months=round(launch/profit,2) if profit>0 else None))
    return dict(landed=landed,gross_pct=round(100*margin/price,2),contribution=contribution,
                contribution_pct=round(100*contribution/price,2),capital=launch,
                break_even=needed(0),target_units=needed(money(target)) if target is not None else None,rows=rows)

def score(values,weights):
    if len(values)!=len(weights) or any(type(v) not in (int,float) or not 0<=v<=10 for v in values):
        raise ValueError("Invalid ratings")
    return round(sum(v*w for v,w in zip(values,weights))/10,2)

def assess(p,b,rejected):
    points = score(p["ratings"],WEIGHTS)
    reasons = list(p["failures"])
    if p["name"].strip().casefold() in rejected:
        reasons.append("Previously rejected")
    moq = p["moq"]
    if moq is not None and moq>=500:
        reasons.append("MOQ")
    models = {}
    viable = False
    for name,channel in p["channels"].items():
        models[name]={k:finance(channel[k],b.get("target")) for k in ("low","central","high")}
        central = models[name]["central"]
        if central["capital"]<=money(b["budget"]) and central["contribution"]>0 and 0<channel["central"]["order"]<500 and (moq is None or channel["central"]["order"]>=moq):
            viable=True
    if models and all(m["central"]["capital"]>money(b["budget"]) for m in models.values()):
        reasons.append("Above budget")
    grades=p["grades"]
    if len(grades)!=8 or any(g not in list("ABCDE") for g in grades):
        raise ValueError("Eight grades A-E required")
    grade=max(grades)
    verdict="Monitor"
    if reasons or points<60:
        verdict="Reject"
    elif viable and points>=70 and grade<="C":
        verdict="Validate"
        if points>=80 and grade<="B" and moq is not None and p.get("reviewed") and p.get("sources") and not p.get("unknowns"):
            verdict="Pursue"
    return dict(name=p["name"],score=points,confidence=grade,defence=score(p["defence"],[25,25,20,15,15]),
                verdict=verdict,reasons=reasons,models=models)

def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))

def save(path,data):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,default=str,indent=2),encoding="utf8")
    tmp.replace(path)

def main(cmd,*args):
    if cmd=="setup":
        root=Path(args[0]).expanduser().resolve()
        if root.is_relative_to(Path(__file__).resolve().parent):
            raise ValueError("Choose storage outside plugin")
        root.mkdir(parents=True,exist_ok=True)
        CONFIG.write_text(str(root),encoding="utf8")
    if cmd=="doctor":
        return dict(python=sys.version,configured=CONFIG.exists(),optional={k:bool(find_spec(k)) for k in ["openpyxl","playwright"]})
    root=Path(CONFIG.read_text(encoding="utf8"))
    with closing(sqlite3.connect(root/"nh.sqlite")) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS records(kind,key,value,stamp,PRIMARY KEY(kind,key))")
        db.execute("BEGIN IMMEDIATE")
        def get(kind):
            return {k:json.loads(v) for k,v in db.execute("SELECT key,value FROM records WHERE kind=? ORDER BY stamp",(kind,))}
        def put(kind,key,value):
            db.execute("INSERT OR REPLACE INTO records VALUES(?,?,?,?)",(kind,key,json.dumps(value),time.time()))
        active=get("state").get("active")
        if cmd=="start":
            if active: raise ValueError("Resume active run")
            brief=read(args[0])
            if not money(brief["budget"]): raise ValueError("Enter budget")
            active=uuid.uuid4().hex[:12]
            folder=root/active
            folder.mkdir()
            save(folder/"brief.json",brief)
            put("state","active",active)
        if cmd=="put":
            kind,key,file=args
            if kind not in ("feedback","rejected","preferences","cache"): raise ValueError(kind)
            put(kind,key.strip().casefold(),read(file))
        elif cmd=="clear":
            db.execute("DELETE FROM records WHERE kind='rejected' AND key=?",(args[0].strip().casefold(),))
        elif cmd=="list":
            return get(args[0])
        elif cmd=="cached":
            row=db.execute("SELECT value,stamp FROM records WHERE kind='cache' AND key=?",(args[0].casefold(),)).fetchone()
            return json.loads(row[0]) if row and time.time()-row[1]<86400*float(args[1]) else None
        elif cmd in ("log","finish","analyse","audit"):
            run=args[0]
            if not run.isalnum() or not (root/run/"brief.json").exists(): raise ValueError("Invalid run")
            folder=root/run
            if cmd=="analyse":
                results=[assess(p,read(folder/"brief.json"),get("rejected")) for p in read(folder/"products.json")]
                results.sort(key=lambda x:("Pursue Validate Monitor Reject".split().index(x["verdict"]),-x["score"]))
                save(folder/"results.json",results)
                return [(r["name"],r["score"],r["verdict"]) for r in results if r["verdict"]!="Reject"][:5]
            if cmd=="finish" and active!=run: raise ValueError("Inactive run")
            if cmd=="log":
                put(run,args[1],dict(time=datetime.now(timezone.utc).isoformat(),data=read(args[2])))
            save(folder/"audit.json",get(run))
            if cmd=="finish":
                put("state","active",None)
                active=None
        elif cmd not in ("setup","status","start"): raise ValueError(cmd)
        return dict(root=str(root),active=active,last=next(reversed(get(active)),None) if active else None)

if __name__=="__main__":
    print(json.dumps(main(*sys.argv[1:])))
