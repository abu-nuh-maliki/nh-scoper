import sqlite3,json,time
from contextlib import contextmanager,closing

@contextmanager
def records(root):
    with closing(sqlite3.connect(root/"nh.sqlite")) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS records(kind,key,value,stamp,PRIMARY KEY(kind,key))")
        db.execute("BEGIN IMMEDIATE")
        def get(kind):
            return {k:json.loads(v) for k,v in db.execute("SELECT key,value FROM records WHERE kind=? ORDER BY stamp",(kind,))}
        def put(kind,key,value):
            if len(kind)==12 and all(c in "0123456789abcdef" for c in kind):
                original=key
                i=1
                while db.execute("SELECT 1 FROM records WHERE kind=? AND key=?",(kind,key)).fetchone():
                    i+=1
                    key=f"{original}-{i}"
            db.execute("INSERT OR REPLACE INTO records VALUES(?,?,?,?)",(kind,key,json.dumps(value),time.time()))
        yield db,get,put
