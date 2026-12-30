import json,os,tempfile
from pathlib import Path
from datetime import datetime,timezone

def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))

def save(path,data):
    payload=json.dumps(data,default=str,indent=2,allow_nan=False)
    with tempfile.NamedTemporaryFile(mode="w",dir=path.parent,delete=False,encoding="utf8") as tmp:
        tmp.write(payload)
        tmp.flush()
        os.fsync(tmp.fileno())
    Path(tmp.name).replace(path)

def log(put,run,key,data):
    put(run,key,dict(time=datetime.now(timezone.utc).isoformat(),data=data))
