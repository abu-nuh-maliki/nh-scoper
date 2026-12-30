from filter import key

def group(items):
    groups=[]
    for p in items:
        names={key(x) for x in [p["name"],*p.get("aliases",[])] if key(x)}
        if not names: raise ValueError("Empty identity")
        members=[p]
        for ids,rows in list(groups):
            if ids & names:
                groups.remove((ids,rows))
                names.update(ids)
                members.extend(rows)
        groups.append((names,members))
    for ids,rows in groups:
        yield dict(name=rows[0]["name"],identities=sorted(ids),records=rows)
