"""Merges find-agent candidates and Zola rows into one candidate list.

Names vary between sources ("The Lincoln Marriott Cornhusker" and "Lincoln
Marriott Cornhusker Hotel"), so two rows in the same town are one place when
their distinctive words overlap enough (Jaccard 0.7 or more, or the shorter
name's two or more words all inside the other's). Generic words (hotel, event, center, venue,
the town's own name) do not count toward a match. This is a first pass: the
details step reads each place's own site and address, and a second merge on
address and website domain follows it.

Usage: merge.py FIND_JSON COUNTY OUT_CSV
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


def same(a, b):
    if not a or not b:
        return False
    j = len(a & b) / len(a | b)
    small, big = (a, b) if len(a) <= len(b) else (b, a)
    return j >= 0.7 or (len(small) >= 2 and small <= big)


def main(find_path, county, out_path):
    towns = {re.sub(r" (city|village|town|CDP)$", "", t["name"]): t for t in csv.DictReader(open("data/towns.csv"))
             if t["county"] == county}
    rows = []
    for a in json.load(open(find_path))["agents"]:
        for c in a["candidates"]:
            rows.append({"name": c["name"].strip(), "town": c["town"].strip(), "category": c["category"],
                         "markets_weddings": c["markets_weddings"], "website": c.get("website", ""),
                         "address": c.get("address", ""), "evidence": c["evidence_url"], "source": "agent:" + a["key"]})
    for z in csv.DictReader(open("data/sources/zola.csv")):
        if z["city"] in towns and z["state"] == towns[z["city"]]["state"]:
            rows.append({"name": z["name"], "town": z["city"], "category": "", "markets_weddings": "yes",
                         "website": "", "address": "", "evidence": z["url"], "source": "zola"})
    outside = [r for r in rows if r["town"] not in towns]
    rows = [r for r in rows if r["town"] in towns]
    clusters = []
    for r in rows:
        w = words(r["name"], r["town"])
        for c in clusters:
            if c["town"] == r["town"] and any(same(w, x) for x in c["keys"]):
                c["rows"].append(r); c["keys"].append(w); break
        else:
            clusters.append({"town": r["town"], "rows": [r], "keys": [w]})
    out = []
    for i, c in enumerate(clusters, 1):
        rs = c["rows"]
        pick = lambda k: next((x[k] for x in rs if x[k]), "")
        out.append({"cid": f"{county.split()[0][:4].lower()}-{i:04d}", "name": max((x["name"] for x in rs), key=len),
                    "names": " | ".join(sorted({x["name"] for x in rs})), "town": c["town"], "category": pick("category"),
                    "markets_weddings": "yes" if any(x["markets_weddings"] == "yes" for x in rs) else
                    ("no" if all(x["markets_weddings"] == "no" for x in rs) else "unknown"),
                    "website": pick("website"), "address": pick("address"),
                    "sources": ";".join(sorted({x["source"] for x in rs})),
                    "evidence": " ".join(sorted({x["evidence"] for x in rs}))})
    with open(out_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader(); w.writerows(out)
    print(f"{len(rows)} rows in {county} ({len(outside)} named a town outside it) -> {len(out)} places")


if __name__ == "__main__":
    main(*sys.argv[1:4])
