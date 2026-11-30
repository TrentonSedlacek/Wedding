"""Venues listed on Zola near each town, written to data/sources/zola.csv.

Zola's search page for a town (/wedding-vendors/search/{town}-{st}--wedding-venues)
carries its results as structured data: name, city, coordinates, capacity
min and max, setting, service level, prices and reviews. A page holds at
most 30 venues, nearest first, and the next page loads by a client call this
script does not make, so coverage comes from asking every town: each town's
30 nearest overlap with its neighbors'. A town Zola does not know redirects
and is named in the output. Capacity here is Zola's single max, which does
not say seated or standing.

Usage: zola.py YYYY-MM-DD COUNTY [COUNTY ...]  (or ALL for the 90-minute area, SCOPE60 for the 60-minute one)
"""
import csv, json, re, sys, time, urllib.error, urllib.request

UA = {"User-Agent": "venue-research/0.1"}
OUT = "data/sources/zola.csv"
FIELDS = ["uuid", "slug", "name", "city", "state", "zip", "lat", "lon", "cap_min", "cap_max", "setting",
          "service_level", "price_min", "price_max", "starting_price", "fb_per_person_start", "peak_space_start",
          "offpeak_space_start", "price_tier", "reviews", "rating", "url", "found_by", "read_on"]


def town_slug(name, state):
    base = re.sub(r" (city|village|town|CDP)$", "", name)
    return re.sub(r"[^a-z0-9]+", "-", base.lower()).strip("-") + "-" + state.lower()


def fetch(slug):
    url = f"https://www.zola.com/wedding-vendors/search/{slug}--wedding-venues"
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=40) as resp:
        if resp.geturl() != url:
            return None
        h = resp.read().decode("utf-8", "ignore")
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', h, re.S)
    if not m:
        raise SystemExit(f"{slug}: page has no __NEXT_DATA__ block; Zola's page shape changed")
    pp = json.loads(m.group(1))["props"]["pageProps"]
    loc = (pp.get("vendorSearchData") or {}).get("vendorSearch", {}).get("selectedLocation") or {}
    if loc.get("slug") != slug:
        return None
    return pp["searchResults"]["vendors"]


def cents(v):
    return None if v in (None, "") else round(v / 100)


def main(counties, today):
    scope = "verdict60" if "SCOPE60" in counties else "verdict"
    towns = [t for t in csv.DictReader(open("data/towns.csv")) if t[scope] != "out"
             and ({"ALL", "SCOPE60"} & counties or t["county"] in counties)]
    try:
        seen = {r["uuid"]: r for r in csv.DictReader(open(OUT))}
    except FileNotFoundError:
        seen = {}
    unknown = []
    for n, t in enumerate(towns, 1):
        slug = town_slug(t["name"], t["state"])
        time.sleep(2)
        try:
            vendors = fetch(slug)
        except urllib.error.HTTPError as e:
            vendors = None if e.code in (301, 302, 307, 308, 404) else (_ for _ in ()).throw(e)
        if vendors is None:
            unknown.append(slug)
            continue
        for v in vendors:
            d, p = v.get("details") or {}, v.get("price") or {}
            row = seen.get(v["storefrontUuid"]) or {
                "uuid": v["storefrontUuid"], "slug": v["slug"], "name": v["name"], "city": v.get("city"),
                "state": v.get("stateProvince"), "zip": v.get("postalCode"),
                "lat": (v.get("location") or {}).get("latitude"), "lon": (v.get("location") or {}).get("longitude"),
                "cap_min": (d.get("capacity") or {}).get("min"), "cap_max": (d.get("capacity") or {}).get("max"),
                "setting": ";".join(d.get("venueSetting") or []), "service_level": ";".join(d.get("serviceLevel") or []),
                "price_min": p.get("min"), "price_max": p.get("max"), "starting_price": cents(v.get("startingPriceCents")),
                "fb_per_person_start": cents(d.get("foodAndBeverageStartPriceCentsPerPerson")),
                "peak_space_start": cents(d.get("peakSpaceStartPriceCents")),
                "offpeak_space_start": cents(d.get("offPeakSpaceStartPriceCents")), "price_tier": v.get("priceTier"),
                "reviews": v.get("reviewsCount"), "rating": v.get("averageReviewsRate"),
                "url": f"https://www.zola.com/wedding-vendors/wedding-venues/{v['slug']}", "found_by": "", "read_on": today}
            row["found_by"] = ";".join(sorted(set(filter(None, row["found_by"].split(";"))) | {slug}))
            seen[v["storefrontUuid"]] = row
        print(f"{n}/{len(towns)} {slug}: {len(vendors)}", flush=True)
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader(); w.writerows(seen.values())
    print(f"{len(seen)} venues; towns Zola does not know: {len(unknown)} ({', '.join(unknown)})")


if __name__ == "__main__":
    main(set(sys.argv[2:]), sys.argv[1])
