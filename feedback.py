from collections import Counter

def record(put,key,value):
    if not isinstance(value,dict) or not value.get("decision"):
        raise ValueError("Feedback requires a decision")
    put("feedback",key,value)
    if value["decision"].casefold()=="reject":
        put("rejected",key,value)

def review(get):
    counts=Counter(x["decision"] for x in get("feedback").values())
    return dict(decisions=counts,review_for_approval=[d for d,n in counts.items() if n>=2],weights_changed=False)
