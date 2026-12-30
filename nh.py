"""Natural Home Intelligence local engine. Python 3.10+."""
import sys, json, os, uuid

from pathlib import Path


from importlib.util import find_spec

CONFIG = Path(os.environ.get("NH_CONFIG", Path.home()/".nh-scoper-location"))
from finance import finance
from score import assess
from database import records
from checkpoint import read,save,log
from finance import money
import cache,feedback,pipeline

def main(cmd,*args):
    if cmd=="setup":
        root=Path(args[0]).expanduser().resolve()
        if root.is_relative_to(Path(__file__).resolve().parent):
            raise ValueError("Choose storage outside plugin")
        root.mkdir(parents=True,exist_ok=True)
        CONFIG.write_text(str(root),encoding="utf8")
    if cmd=="doctor":
        return dict(python=sys.version,configured=CONFIG.exists(),optional={k:bool(find_spec(k)) for k in ["openpyxl","pymupdf"]})
    root=Path(CONFIG.read_text(encoding="utf8"))
    with records(root) as (db,get,put):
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
            if kind=="feedback": feedback.record(put,key.strip().casefold(),read(file))
            else: put(kind,key.strip().casefold(),read(file))
        elif cmd=="clear":
            db.execute("DELETE FROM records WHERE kind='rejected' AND key=?",(args[0].strip().casefold(),))
        elif cmd=="list":
            return get(args[0])
        elif cmd=="cached":
            return cache.lookup(db,args[0],args[1])
        elif cmd=="review":
            return feedback.review(get)
        elif cmd in ("log","finish","analyse","audit","collect","prepare","report","dossier"):
            run=args[0]
            if not run.isalnum() or not (root/run/"brief.json").exists(): raise ValueError("Invalid run")
            folder=root/run
            if cmd in ("prepare","collect","report","dossier"):
                return pipeline.run(cmd,folder,db,get,put,args[1:])
            if cmd=="analyse":
                results=[r for p,r in pipeline.analyse(folder,get)]
                log(put,run,"analysis",dict(count=len(results)))
                save(folder/"audit.json",get(run))
                return [(r["name"],r["score"],r["verdict"]) for r in results if r["verdict"]!="Reject"][:5]
            if cmd=="finish" and active!=run: raise ValueError("Inactive run")
            if cmd=="log":
                log(put,run,args[1],read(args[2]))
            save(folder/"audit.json",get(run))
            if cmd=="finish":
                put("state","active",None)
                active=None
        elif cmd not in ("setup","status","start"): raise ValueError(cmd)
        return dict(root=str(root),active=active,last=next(reversed(get(active)),None) if active else None)

if __name__=="__main__":
    print(json.dumps(main(*sys.argv[1:])))
