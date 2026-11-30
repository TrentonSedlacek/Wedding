"""Collects details runs into data/sources/details.json and builds data/venues.csv.

Each workflow journal holds main readings (one record per venue, with
status and capacity) and, for the deep tier, second price readings. Main
records are kept by id, newest run last; second readings are kept beside
them. venues.csv has one row per seeded place with the figures the capacity
and cost views need. Price items from both readers are pooled and
de-duplicated on item, amounts and unit, since the pilot showed two readers
find different items far more often than they disagree on one.

Usage: collect_details.py JOURNAL [JOURNAL ...]
"""
import csv, json, sys

OUT = "data/sources/details.json"


def load(journals):
    try:
        d = json.load(open(OUT))
    except FileNotFoundError:
        d = {"main": {}, "prices": {}, "runs": []}
    for j in journals:
        run = j.split("/")[-2]
        if run in d["runs"]:
            continue
        for line in open(j):
            r = json.loads(line)
            if r.get("type") != "result" or not r.get("result"):
                continue
            for v in r["result"].get("venues", []):
                vid = v.get("id") or v.get("cid")
                if not vid:
                    continue
                if "official_name" in v:  # only main readings carry it; price readings sometimes add status or capacity
                    d["main"][vid] = {**v, "run": run}
                else:
                    d["prices"].setdefault(vid, []).append({**v, "run": run})
        d["runs"].append(run)
    json.dump(d, open(OUT, "w"), indent=1)
    return d


def pooled_prices(main, seconds):
    seen, out = set(), []
    for p in (main.get("prices") or []) + [p for s in seconds for p in s.get("prices") or []]:
        k = (p["item"], p.get("low"), p.get("high"), p["unit"])
        if k not in seen:
            seen.add(k); out.append(p)
    return out


def lo_hi(prices, items, unit):
    vals = [x for p in prices if p["item"] in items and p["unit"] == unit for x in (p.get("low"), p.get("high")) if x is not None]
    return (min(vals), max(vals)) if vals else ("", "")


def main(journals):
    d = load(journals)
    seed = list(csv.DictReader(open("data/venues-seed.csv")))
    rows = []
    for s in seed:
        m = d["main"].get(s["id"])
        if not m:
            rows.append({"id": s["id"], "name": s["name"], "town": s["town"], "state": s["state"], "county": s["county"],
                         "tier": s["tier"], "read": "no"}); continue
        c = m.get("capacity") or {}
        prices = pooled_prices(m, d["prices"].get(s["id"], []))
        rl, rh = lo_hi(prices, {"rental"}, "flat")
        pl, ph = lo_hi(prices, {"per_person_food", "package_per_person"}, "per_person")
        fl, fh = lo_hi(prices, {"fb_minimum"}, "flat")
        best = max(m.get("ratings") or [{}], key=lambda r: r.get("count") or 0)
        second_cat = next((x["catering"]["policy"] for x in d["prices"].get(s["id"], []) if x.get("catering")), "")
        cat = (m.get("catering") or {}).get("policy", "not_stated")
        rows.append({
            "id": s["id"], "name": m.get("official_name") or s["name"], "town": s["town"], "state": s["state"],
            "county": s["county"], "tier": s["tier"], "read": "yes", "status": m.get("status", ""), "type": m.get("type", ""),
            "markets_weddings": m.get("markets_weddings", ""), "website": m.get("website", ""), "address": m.get("address", ""),
            "seated_max": c.get("seated_max"), "standing_max": c.get("standing_max"), "ceremony_max": c.get("ceremony_max"),
            "unlabeled_max": c.get("unlabeled_max"), "min_guests": c.get("min_guests"),
            "catering": cat if cat != "not_stated" or not second_cat else second_cat,
            "alcohol": (m.get("alcohol") or {}).get("policy", "not_stated"), "rental_low": rl, "rental_high": rh, "per_person_low": pl,
            "per_person_high": ph, "fb_min_low": fl, "fb_min_high": fh, "price_items": len(prices),
            "rating": best.get("rating", ""), "rating_count": best.get("count", ""), "rating_source": best.get("source", ""),
            "pages_read": len(m.get("pages_read") or []), "run": m["run"]})
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open("data/venues.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader(); w.writerows(rows)
    read = [r for r in rows if r["read"] == "yes"]
    op = [r for r in read if r["status"] == "operating"]
    has = lambda r, k: r.get(k) not in (None, "")
    print(f"{len(read)} of {len(rows)} read; operating {len(op)}; seated stated {sum(has(r, 'seated_max') for r in op)}; "
          f"any capacity {sum(any(has(r, k) for k in ('seated_max', 'standing_max', 'ceremony_max', 'unlabeled_max')) for r in op)}; "
          f"rated {sum(has(r, 'rating') for r in op)}")


if __name__ == "__main__":
    main(sys.argv[1:])
