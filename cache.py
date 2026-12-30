import time,json

def lookup(db,key,days):
    row=db.execute("SELECT value,stamp FROM records WHERE kind='cache' AND key=?",(key.strip().casefold(),)).fetchone()
    if row and 0<=time.time()-row[1]<86400*float(days):
        return json.loads(row[0])
