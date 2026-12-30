from checkpoint import read,save,log
from collect import batch
from compare import normalise
from deduplicate import group
from filter import failures,key
from report import render
from score import assess

def analyse(folder,get):
    brief=read(folder/"brief.json")
    rejected=get("rejected")
    pairs=[]
    products=read(folder/"products.json")
    # Preserve aliases and exclusions across the handover even if the evaluator
    # only returned a canonical name. Re-evaluate current bans after clearing.
    screened=folder/"screened.json"
    by_name={}
    if screened.exists():
        for cluster in read(screened):
            for identity in cluster["identities"]:
                by_name[identity]=cluster
    for p in products:
        aliases=set(p.get("aliases",[]))
        tags=set(p.get("tags",[]))
        for name in [p["name"],*aliases]:
            match=by_name.get(key(name))
            if match:
                aliases.update(match["identities"])
                for raw in match["records"]:
                    tags.update(raw.get("tags",[]))
        p["aliases"]=sorted(aliases)
        p["tags"]=sorted(tags)
    for g in group(products):
        if len(g["records"])>1:
            raise ValueError("Resolve duplicate product or alias before ranking: "+g["name"])
    for p in products:
        result=assess(p,brief,rejected)
        pairs.append((p,result))
    pairs.sort(key=lambda pair:("Pursue Validate Monitor Reject".split().index(pair[1]["verdict"]),-pair[1]["score"]))
    save(folder/"results.json",[r for p,r in pairs])
    return pairs

def run(cmd,folder,db,get,put,args):
    if cmd=="collect":
        data=list(batch(read(args[0]),db,put,float(args[1]) if len(args)>1 else 7))
        from uuid import uuid4
        batch_path=folder/("batch-"+uuid4().hex[:12]+".json")
        save(batch_path,data)
        save(folder/"collection.json",data)
        pending=[x["url"] for x in data if x.get("deferred")]
        if pending:
            save(batch_path.with_suffix(".pending.json"),pending)
        info=dict(batch=batch_path.name, pending=len(pending),
                  retry_after=max((x.get("retry_after",0) for x in data),default=0),
                  pages=len(data),errors=sum("error" in x for x in data),reused=sum(x["cached"] for x in data))
    elif cmd=="prepare":
        brief=read(folder/"brief.json")
        rejected=get("rejected")
        groups=list(group(read(folder/"candidates.json")))
        for g in groups:
            for p in g["records"]:
                p["failures"]=failures(dict(p,aliases=g["identities"]),brief,rejected)
                for o in p.get("offers",[]):
                    try: o.update(normalise(o))
                    except (ValueError,KeyError,TypeError): o["warning"]="Check price, units or exchange rate"
        save(folder/"screened.json",groups)
        info=dict(unique=len(groups),records=sum(len(g["records"]) for g in groups))
    else:
        pairs=analyse(folder,get)
        if cmd=="dossier":
            pairs=[x for x in pairs if x[0]["name"].casefold()==args[1].casefold()]
            if len(pairs)!=1: raise ValueError("Specify one unique product")
        info=dict(files=render(folder,pairs,args[0],cmd=="dossier"))
    log(put,folder.name,cmd,info)
    save(folder/"audit.json",get(folder.name))
    return info
