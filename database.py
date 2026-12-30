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
            db.execute("INSERT OR REPLACE INTO records VALUES(?,?,?,?)",(kind,key,json.dumps(value),time.time()))
        yield db,get,put
