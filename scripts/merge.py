"""Merges find-agent candidates and Zola rows into one candidate list.

Names vary between sources ("The Lincoln Marriott Cornhusker" and "Lincoln
Marriott Cornhusker Hotel"), so two rows in the same town are one place when
their distinctive words overlap enough (Jaccard 0.7 or more, or the shorter
name's two or more words all inside the other's). Generic words (hotel, event, center, venue,
the town's own name) do not count toward a match. This is a first pass: the
details step reads each place's own site and address, and a second merge on
address and website domain follows it.

Usage: merge.py OUT_CSV FIND_JSON [FIND_JSON ...]

Places are kept when their town is in the 60-minute scope (verdict60 in
data/towns.csv); the rest go to OUT-outside.csv for the 90-minute ring.
"""
import csv, json, re, sys

GENERIC = {"the", "and", "of", "at", "a", "an", "llc", "inc", "co", "hotel", "inn", "event", "events", "center",
           "centre", "venue", "venues", "hall", "room", "rooms", "ballroom", "banquet", "club", "company", "ne",
           "nebraska", "iowa", "ia", "mo", "on", "by", "space", "spaces", "house", "restaurant", "lounge", "bar", "grill",
           "pub", "taproom", "brewery", "brewing", "church", "chapel", "park", "shelter", "golf", "country",
           "downtown", "original", "s"}


def words(name, town):
    w = set(re.findall(r"[a-z0-9]+", name.lower().replace("&", " and ").replace("'", "")))
    return (w - GENERIC - set(re.findall(r"[a-z]+", town.lower()))) or w


# Words that name one location of a chain. Two names in one town merge only when they name the same location,
# or neither names one: "Hilton Garden Inn Omaha West" is not "Hilton Garden Inn Omaha". A parenthesis that names a
# room ("East Community Room") is about a space inside one place, so it is not read as a location.
LOCATION = re.compile(r"\b(west|east|north|south|northwest|southwest|downtown|old market|midtown|airport|village pointe|"
                      r"regency|aksarben|benson|dundee|millard|elkhorn|legacy|haymarket|capitol district|riverfront)\b", re.I)


def location_of(name):
    outside = re.sub(r"\([^)]*\b(room|hall|ballroom|suite|lounge|center|centre|space|terrace)\b[^)]*\)", " ", name, flags=re.I)
    return frozenset(m.group(1).lower() for m in LOCATION.finditer(outside))


def same(a, b):
    if not a or not b:
        return False
    j = len(a & b) / len(a | b)
    small, big = (a, b) if len(a) <= len(b) else (b, a)
    return j >= 0.7 or (len(small) >= 2 and small <= big)


ALIASES = {"elkhorn": "Omaha", "millard": "Omaha", "offutt afb": "Offutt AFB", "offutt": "Offutt AFB"}
STATE_WORDS = {"ne": "NE", "nebraska": "NE", "ia": "IA", "iowa": "IA", "mo": "MO", "missouri": "MO"}


def place_key(town, default_state, names):
    """(name, state) for a town string such as "Blair", "Blair NE", "Oakland (Iowa)" or "Elkhorn (part of Omaha)"."""
    t = re.sub(r"\(part of omaha\)", "", town.lower()).strip()
    state = None
    m = re.search(r"[\s,(]+(ne|nebraska|ia|iowa|mo|missouri)\)?$", t)
    if m:
        state, t = STATE_WORDS[m.group(1)], t[:m.start()].strip()
    t = re.sub(r"\s*\(.*?\)", "", t).strip()  # "Omaha (Florence)", "Bellevue (near Omaha)"
    t = ALIASES.get(t, t)
    hits = [k for k in names if k[0].lower() == t.lower()]
    if state:
        hits = [k for k in hits if k[1] == state]
    if len(hits) > 1:
        hits = [k for k in hits if k[1] == default_state] or hits
    return hits[0] if len(hits) == 1 else None


def main(out_path, *find_paths):
    towns = {(re.sub(r" (city|village|town|CDP)$", "", t["name"]), t["state"]): t for t in csv.DictReader(open("data/towns.csv"))}
    rows, outside = [], []
    for path in find_paths:
        d = json.load(open(path))
        for a in d["agents"]:
            # A town name shared by two states (Weston, Avoca, Oakland) goes to the state the agent's region names.
            # The Sarpy and Pottawattamie run's shared names (Oakland, Avoca, Weston) were all Iowa towns.
            default = "IA" if ("sarpy-pott" in path or re.search(r"iowa|pott|harrison|mills|shelby|-ia$|cb-", a["key"])) else "NE"
            for c in a["candidates"]:
                m = re.search(r",\s*(IA|NE|MO|Iowa|Nebraska)\b", c.get("address") or "")
                k = place_key(c["town"], STATE_WORDS[m.group(1).lower()] if m else default, towns)
                r = {"name": c["name"].strip(), "town": k[0] if k else c["town"].strip(), "state": k[1] if k else "",
                     "category": c["category"], "markets_weddings": c["markets_weddings"], "website": c.get("website", ""),
                     "address": c.get("address", ""), "evidence": c["evidence_url"], "source": f"{path.rsplit('/', 1)[-1][5:-5]}:{a['key']}"}
                (rows if k and towns[k]["verdict60"] != "out" else outside).append(r)
    for z in csv.DictReader(open("data/sources/zola.csv")):
        k = (z["city"], z["state"])
        r = {"name": z["name"], "town": z["city"], "state": z["state"], "category": "", "markets_weddings": "yes",
             "website": "", "address": "", "evidence": z["url"], "source": "zola"}
        (rows if k in towns and towns[k]["verdict60"] != "out" else outside).append(r)
    clusters = []
    for r in rows:
        w = words(r["name"], r["town"])
        for c in clusters:
            if ((c["town"], c["state"]) == (r["town"], r["state"]) and location_of(r["name"]) == c["loc"]
                    and any(same(w, x) for x in c["keys"])):
                c["rows"].append(r); c["keys"].append(w); break
        else:
            clusters.append({"town": r["town"], "state": r["state"], "rows": [r], "keys": [w], "loc": location_of(r["name"])})
    out = []
    for c in clusters:
        rs = c["rows"]
        pick = lambda k: next((x[k] for x in rs if x[k]), "")
        out.append({"name": max((x["name"] for x in rs), key=len), "names": " | ".join(sorted({x["name"] for x in rs})),
                    "town": c["town"], "state": c["state"], "county": towns[(c["town"], c["state"])]["county"],
                    "category": pick("category"),
                    "markets_weddings": "yes" if any(x["markets_weddings"] == "yes" for x in rs) else
                    ("no" if all(x["markets_weddings"] == "no" for x in rs) else "unknown"),
                    "website": pick("website"), "address": pick("address"),
                    "sources": ";".join(sorted({x["source"] for x in rs})),
                    "evidence": " ".join(sorted({x["evidence"] for x in rs}))})
    out.sort(key=lambda r: (r["county"], r["town"], r["name"].lower()))
    with open(out_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader(); w.writerows(out)
    with open(out_path.replace(".csv", "-outside.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(outside[0]))
        w.writeheader(); w.writerows(outside)
    print(f"{len(rows)} rows in scope -> {len(out)} places; {len(outside)} rows outside the 60-minute scope or unmatched, kept aside")


if __name__ == "__main__":
    main(*sys.argv[1:])
