"""Pulls a details workflow's results out of its journal and measures them.

Writes the venues to OUT_JSON and prints: how many came back, status, how
often capacity, prices, catering and ratings were stated, and how the blind
re-reads agree with the first reading on the venues both read.

Usage: details_report.py JOURNAL OUT_JSON
"""
import json, sys
from collections import Counter


def main(journal, out_path):
    res = [json.loads(l)["result"] for l in open(journal) if json.loads(l).get("type") == "result"]
    res = [r for r in res if r]
    first, checks = [], []
    for r in res:
        vs = r.get("venues", [])
        (checks if vs and "official_name" not in vs[0] else first).extend(vs)
    json.dump({"venues": first, "checks": checks}, open(out_path, "w"), indent=1)
    n = len(first)
    pct = lambda k: f"{k} ({round(100 * k / n) if n else 0}%)"
    op = [v for v in first if v["status"] == "operating"]
    cap = lambda v, k: v["capacity"].get(k) is not None
    print(f"venues returned {n}; checks {len(checks)}")
    print("status", Counter(v["status"] for v in first).most_common())
    print("type", Counter(v["type"] for v in op).most_common())
    print("markets weddings", Counter(v["markets_weddings"] for v in op).most_common())
    m = len(op)
    for k in ("seated_max", "standing_max", "ceremony_max", "unlabeled_max", "min_guests"):
        print(f"  {k}: {sum(cap(v, k) for v in op)} of {m}")
    anycap = sum(any(cap(v, k) for k in ("seated_max", "standing_max", "ceremony_max", "unlabeled_max")) for v in op)
    print(f"  any capacity: {anycap} of {m}")
    has = lambda v, items: any(p["item"] in items and p["low"] is not None for p in v["prices"])
    print(f"  any price: {sum(bool(v['prices']) for v in op)} of {m}; rental: {sum(has(v, {'rental', 'hourly'}) for v in op)}; "
          f"per person: {sum(has(v, {'per_person_food', 'package_per_person'}) for v in op)}; "
          f"total computable (rental or minimum, plus per person or all-in): "
          f"{sum((has(v, {'rental', 'hourly', 'fb_minimum'}) and has(v, {'per_person_food', 'package_per_person'})) or (has(v, {'rental', 'hourly'}) and v['catering']['policy'] in ('outside_allowed', 'none_provided')) for v in op)}")
    print("  catering", Counter(v["catering"]["policy"] for v in op).most_common())
    print(f"  rated: {sum(bool(v['ratings']) for v in op)} of {m}; searches used {sum(v.get('searches_used', 0) for v in first)}; "
          f"pages read {sum(len(v.get('pages_read', [])) for v in first)}, failed {sum(len(v.get('pages_failed') or []) for v in first)}")
    by = {v["cid"]: v for v in first}
    print("blind re-read vs first reading (seated / standing / unlabeled / catering):")
    for c in checks:
        f = by.get(c["cid"])
        if not f:
            print(" ", c["cid"], "not in first reading"); continue
        pair = lambda k: (f["capacity"].get(k), c["capacity"].get(k))
        print(" ", c["cid"], f["official_name"][:34], pair("seated_max"), pair("standing_max"), pair("unlabeled_max"),
              (f["catering"]["policy"], c["catering"]["policy"]), f"prices {len(f['prices'])}/{len(c['prices'])}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
