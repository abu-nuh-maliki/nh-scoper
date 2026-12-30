"""Defaults, model routing, audit summaries and resumption pointers."""
from collections import Counter
from pathlib import Path
from checkpoint import read, save

ROLES = "scout extract screen problems strategy verify demand sourcing regulatory evaluate critic".split()
PRESETS = {"Low-cost launch":{"budget":10000}, "Natural Home":{"category":"healthier homes"},
           "Experimental":{"focus":"prototypes and crowdfunding"}, "Consumables":{"repeat":True},
           "Premium":{"target_customer":"affluent households"}, "Wildcard":{"category":"director chooses"}}
EXCLUSIONS = "food/beverages|supplements|cosmetics/skincare|medical devices|pharmaceuticals|electrical|batteries|hazardous chemicals|perishables|refrigeration|bulky|fragile|animal ingredients|incompatible with Islamic principles|specialist installation|extensive support|clothing/footwear|extensive regulatory approval|digital products|services".split("|")
MARKETS = "US, UK, Canada, Australia, New Zealand, Germany, Austria, Switzerland, France, Japan, other GCC".split(", ")


def routing(mode):
    plan={role:"sonnet" for role in ROLES}
    plan.update(scout="haiku",extract="haiku",screen="haiku")
    if mode=="economy":
        plan.update(problems="haiku",sourcing="haiku")
    elif mode in ("standard","deep"):
        plan.update(strategy="opus",critic="opus")
        if mode=="deep":
            plan.update(scout="sonnet",evaluate="opus")
    else:
        raise ValueError("Unknown mode")
    return plan


def settings(data,prefs):
    preset=data.get("preset","Custom")
    presets={**PRESETS,**prefs.get("presets",{})}
    if preset not in presets and preset!="Custom":
        raise ValueError("Unknown preset")
    brief={"mode":"standard","exclusions":EXCLUSIONS,"markets":MARKETS,"pause":False,
           **prefs.get("defaults",{}),**presets.get(preset,{}),**data}
    brief["mode"]=brief["mode"].lower()
    brief["routing"]=routing(brief["mode"])
    for field in ("exclusions","markets"):
        if not isinstance(brief[field],list) or not all(isinstance(x,str) for x in brief[field]):
            raise ValueError("Use a list for "+field)
    if brief.get("min_price",0)>brief.get("max_price",float("inf")):
        raise ValueError("Invalid price range")
    return brief


def summary(folder,events):
    models,roles=Counter(),Counter()
    tokens=[]
    queries=pages=reused=blocked=0
    sources=set()
    times=[]
    for e in events.values():
        from datetime import datetime
        times.append(datetime.fromisoformat(e["time"]))
        data=e["data"]
        if not isinstance(data,dict): continue
        queries+=len(data.get("queries") or [])
        sources.update(s["url"] for s in data.get("sources",[]) if isinstance(s,dict) and s.get("url"))
        if "agent" in data:
            roles[data["agent"]]+=1
            models[data.get("model") or "unknown"]+=1
            if type(data.get("tokens")) is int:
                tokens.append(data["tokens"])
        if "pages" in data and "reused" in data:
            pages+=data["pages"]
            reused+=data["reused"]
            blocked+=data["errors"]
    results=read(folder/"results.json") if (folder/"results.json").exists() else []
    tips=[]
    if blocked: tips.append("Switch blocked sources to public alternatives before retrying.")
    if pages and not reused: tips.append("Check cache expiry before repeating stable lookups.")
    if sum(roles.values())>len(tokens): tips.append("Agent usage is partially or wholly unmeasured.")
    data=dict(distinct_logged_urls=len(sources),checkpoint_span_seconds=(max(times)-min(times)).total_seconds() if times else None,events=len(events),agents=roles,models=models,queries=queries,pages=pages,
              cached=reused,failed=blocked,measured_tokens=sum(tokens) if tokens else None,
              measured_calls=len(tokens),decisions=Counter(r["verdict"] for r in results),
              recommendations=tips)
    save(folder/"usage.json",data)
    return data
