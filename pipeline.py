from checkpoint import read,save,log
from collect import batch
from compare import normalise
from deduplicate import group
from filter import failures
from evidence import check
from report import render
from score import assess

def analyse(folder,get):
    brief=read(folder/"brief.json")
    rejected=get("rejected")
    pairs=[]
    for p in read(folder/"products.json"):
        gaps=check(p)
        if gaps:
            p["unknowns"]=list(p.get("unknowns",[]))+gaps
        result=assess(p,brief,rejected)
        result["evidence_gaps"]=gaps
        pairs.append((p,result))
    pairs.sort(key=lambda pair:("Pursue Validate Monitor Reject".split().index(pair[1]["verdict"]),-pair[1]["score"]))
    save(folder/"results.json",[r for p,r in pairs])
    return pairs

def run(cmd,folder,db,get,put,args):
    if cmd=="collect":
        data=list(batch(read(args[0]),db,put,float(args[1]) if len(args)>1 else 7))
        save(folder/"collection.json",data)
        info=dict(pages=len(data),errors=sum("error" in x for x in data),reused=sum(x["cached"] for x in data))
    elif cmd=="prepare":
        brief=read(folder/"brief.json")
        rejected=get("rejected")
        groups=list(group(read(folder/"candidates.json")))
        for g in groups:
            for p in g["records"]:
                p["failures"]=failures(p,brief,rejected)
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
