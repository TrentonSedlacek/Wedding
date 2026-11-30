"""Collects the cost research workflow into data/costs.csv, one row per sourced figure.

Rows keep the source's own number, unit, kind and scope; nothing is converted or averaged here.
Exact repeats (same URL, item and numbers) are dropped. Prints how many figures each category has
and, for each category, the Nebraska figures by unit so a summary can be written from them.

Usage: collect_costs.py JOURNAL
"""
import csv, json, sys
from collections import defaultdict

FIELDS = ["category", "item", "low", "high", "typical", "unit", "stat", "scope", "guests", "data_year", "published",
          "source", "source_type", "url", "read_directly", "quote", "note"]


def main(journal):
    rows, seen = [], set()
    for line in open(journal):
        r = json.loads(line)
        if r.get("type") != "result" or not r.get("result"):
            continue
        for f in r["result"].get("facts", []):
            k = (f.get("url"), f.get("item"), f.get("low"), f.get("high"), f.get("typical"))
            if k in seen:
                continue
            seen.add(k)
            rows.append({k2: f.get(k2) for k2 in FIELDS})
    rows.sort(key=lambda f: (f["category"], f["scope"] or "", f["unit"], f["source"] or ""))
    with open("data/costs.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader(); w.writerows(rows)
    by = defaultdict(list)
    for f in rows:
        by[f["category"]].append(f)
    print(f"{len(rows)} figures; read directly {sum(bool(f['read_directly']) for f in rows)}")
    for cat, fs in sorted(by.items(), key=lambda kv: -len(kv[1])):
        ne = [f for f in fs if "united states" not in (f["scope"] or "").lower()]
        print(f"{cat}: {len(fs)} ({len(ne)} local)")


if __name__ == "__main__":
    main(sys.argv[1])
