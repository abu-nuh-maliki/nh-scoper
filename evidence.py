"""Validate structure and coverage. The director must verify the actual claims."""
from datetime import date
from urllib.parse import urlsplit

AREAS = ("traction", "availability", "demand", "competition", "manufacturing",
         "prices", "finances", "regulation")


def valid_source(s):
    try:
        u = urlsplit(s["url"])
        return bool(u.hostname and u.scheme in ("http", "https") and
                    date.fromisoformat(s["date"]) <= date.today() and s["claim"].strip())
    except (ValueError, KeyError, TypeError, AttributeError):
        return False


def audit(p):
    gaps, coverage = [], {a: set() for a in AREAS}
    grades = list(p["grades"])
    if len(grades) != 8 or any(g not in list("ABCDE") for g in grades):
        raise ValueError("Eight grades A-E required")
    for source in p.get("sources", []):
        if not valid_source(source):
            gaps.append("Incomplete URL, access date or claim")
            continue
        origin = source.get("origin") or urlsplit(source["url"]).hostname.removeprefix("www.")
        for area in source.get("areas", []):
            if area in coverage:
                coverage[area].add(origin.casefold().strip())
    for i, area in enumerate(AREAS):
        count = len(coverage[area])
        if count == 0:
            gaps.append("Missing evidence for " + area)
            grades[i] = "E"
        elif grades[i] == "A" and count < 2:
            grades[i] = "B"
            gaps.append("Independent corroboration missing for " + area)
    if len(set.union(*coverage.values())) < 2:
        gaps.append("Insufficient independent evidence")
        grades = [max(g,"C") for g in grades]
    if p.get("moq") is None:
        gaps.append("MOQ unknown")
    if not p.get("channels"):
        gaps.append("Financial inputs incomplete")
    queries = p.get("uae_queries", {})
    if not (str(queries.get("en") or "").strip() and
            any("\u0621" <= c <= "\u064a" for c in str(queries.get("ar","")))):
        gaps.append("UAE verification requires English and Arabic searches")
    if not p.get("reviewed") or not p.get("critique"):
        gaps.append("Independent assessment incomplete")
    if not p.get("cost_basis"):
        gaps.append("Missing financial assumptions")
    return list(dict.fromkeys(gaps)), dict(zip(AREAS, grades))


def check(p):
    return audit(p)[0]
