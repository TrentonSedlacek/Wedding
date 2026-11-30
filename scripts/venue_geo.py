"""Places every venue and times the drive to it with three engines.

Location: the Census geocoder on the address the details pass read; else
the coordinates on the venue's Zola listing; else its town's center
(geo_basis says which). Drive time: Valhalla (single routes, since its
matrix leaves anything past about 60 minutes blank), OSRM (table) and
BRouter, the same three engines as data/towns.csv, and their median.
Results are cached in data/route_cache_venues.json, so a rerun only asks
for new places. Writes data/venue_geo.csv.
"""
import csv, json, re, statistics, sys, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from towns import ORIGIN  # noqa: E402

UA = {"User-Agent": "venue-research/0.1"}
CACHE = "data/route_cache_venues.json"


def get(url, data=None):
    req = urllib.request.Request(url, data=data, headers={**UA, **({"Content-Type": "application/json"} if data else {})})
    with urllib.request.urlopen(req, timeout=90) as resp:
        return json.load(resp)


def geocode(address, cache):
    key = "geo:" + address
    if key not in cache:
        time.sleep(0.3)
        u = ("https://geocoding.geo.census.gov/geocoder/locations/onelineaddress?benchmark=Public_AR_Current&format=json&address="
             + urllib.parse.quote(address))
        try:
            m = get(u)["result"]["addressMatches"]
        except urllib.error.HTTPError as e:
            if e.code != 400:
                raise
            m = []  # the geocoder refuses some free-form addresses; the venue falls back to Zola or its town
        cache[key] = [m[0]["coordinates"]["y"], m[0]["coordinates"]["x"]] if m else None
    return cache[key]


def valhalla(pt, cache):
    key = f"val:{pt[0]:.5f},{pt[1]:.5f}"
    if key not in cache:
        time.sleep(0.6)
        body = json.dumps({"locations": [{"lat": ORIGIN[0], "lon": ORIGIN[1]}, {"lat": pt[0], "lon": pt[1]}],
                           "costing": "auto", "units": "miles"}).encode()
        try:
            cache[key] = round(get("https://valhalla1.openstreetmap.de/route", body)["trip"]["summary"]["time"] / 60, 1)
        except urllib.error.HTTPError as e:
            if e.code != 400:
                raise
            cache[key] = None
    return cache[key]


def brouter(pt, cache):
    key = f"bro:{pt[0]:.5f},{pt[1]:.5f}"
    if key not in cache:
        time.sleep(1.0)
        try:
            p = get(f"https://brouter.de/brouter?lonlats={ORIGIN[1]},{ORIGIN[0]}|{pt[1]},{pt[0]}"
                    "&profile=car-fast&alternativeidx=0&format=geojson")["features"][0]["properties"]
            cache[key] = round(int(p["total-time"]) / 60, 1)
        except urllib.error.HTTPError as e:
            if e.code != 400:
                raise
            cache[key] = None
    return cache[key]


def main():
    try:
        cache = json.load(open(CACHE))
    except FileNotFoundError:
        cache = {}
    venues = [v for v in csv.DictReader(open("data/venues.csv"))]
    towns = {(re.sub(r" (city|village|town|CDP)$", "", t["name"]), t["state"]): t for t in csv.DictReader(open("data/towns.csv"))}
    zola = {z["name"].lower(): z for z in csv.DictReader(open("data/sources/zola.csv"))}
    rows = []
    for n, v in enumerate(venues, 1):
        pt, basis = None, ""
        addr = (v.get("address") or "").strip()
        if re.search(r"\d", addr):
            pt = geocode(addr, cache); basis = "address" if pt else ""
        if not pt and v["name"].lower() in zola and zola[v["name"].lower()]["lat"]:
            z = zola[v["name"].lower()]; pt, basis = (float(z["lat"]), float(z["lon"])), "zola"
        if not pt:
            t = towns[(v["town"], v["state"])]; pt, basis = (float(t["lat"]), float(t["lon"])), "town"
        rows.append({"id": v["id"], "lat": round(pt[0], 6), "lon": round(pt[1], 6), "geo_basis": basis})
        if n % 100 == 0:
            json.dump(cache, open(CACHE, "w")); print(f"geocoded {n}/{len(venues)}", flush=True)
    for i in range(0, len(rows), 90):
        chunk = rows[i:i + 90]
        coords = ";".join(f"{r['lon']},{r['lat']}" for r in [{"lon": ORIGIN[1], "lat": ORIGIN[0]}] + chunk)
        d = get(f"https://router.project-osrm.org/table/v1/driving/{coords}?sources=0")
        for r, s in zip(chunk, d["durations"][0][1:]):
            r["osrm_min"] = None if s is None else round(s / 60, 1)
        time.sleep(1.5)
    with ThreadPoolExecutor(max_workers=2) as pool:  # Valhalla and BRouter at once, each one request at a time
        for n, r in enumerate(rows, 1):
            pt = (r["lat"], r["lon"])
            fv, fb = pool.submit(valhalla, pt, cache), pool.submit(brouter, pt, cache)
            r["valhalla_min"], r["brouter_min"] = fv.result(), fb.result()
            times = [t for t in (r["valhalla_min"], r["osrm_min"], r["brouter_min"]) if t is not None]
            r["median_min"] = round(statistics.median(times), 1) if times else None
            r["min_min"] = min(times) if times else None
            if n % 50 == 0:
                json.dump(cache, open(CACHE, "w")); print(f"routed {n}/{len(rows)}", flush=True)
    json.dump(cache, open(CACHE, "w"))
    with open("data/venue_geo.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    c = lambda b: sum(r["geo_basis"] == b for r in rows)
    print(f"{len(rows)} venues: address {c('address')}, zola {c('zola')}, town center {c('town')}; "
          f"within 60 by any engine {sum((r['min_min'] or 999) <= 60 for r in rows)}")


if __name__ == "__main__":
    main()
