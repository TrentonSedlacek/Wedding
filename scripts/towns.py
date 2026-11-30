"""Every Census place (town or CDP) within a drive-time limit of the origin.

Reads the Census Gazetteer place file, keeps places within a straight-line
radius, asks the public Valhalla server (FOSSGIS, valhalla1.openstreetmap.de) for
driving minutes from the origin, and writes data/towns.csv. Valhalla's times
run close to typical no-traffic estimates (Lincoln 58 min); the OSRM demo
read 66 for Lincoln and 97 for Columbus against Valhalla's 76, so OSRM is not
used, except as a fast prefilter: a place OSRM puts over PREFILTER_MIN is
not routed (Valhalla has read 12 to 22 percent faster than OSRM).

The public matrix endpoint returns a blank time for any pair past about 60
minutes (a point it left blank routed at 94 minutes on /route), so the
matrix is used only for the near places and every blank is routed singly.
Route answers are cached in data/route_cache.json so a rerun does not ask
again.
"""
import csv, json, math, sys, time, urllib.error, urllib.request

ORIGIN = (41.2588, -96.0272)  # 72nd St and Dodge St, Omaha
STATES = {"NE", "IA", "MO", "KS", "SD"}
RADIUS_MI = 110  # a 100-minute drive never reaches further in a straight line here
MATRIX_MI = 90  # the public matrix refuses any point over 150 km away; further points use /route
KEEP_MIN = 100
PREFILTER_MIN = 135
OSRM = "https://router.project-osrm.org/table/v1/driving/"
CACHE = "data/route_cache.json"  # 90-minute limit plus a 10-minute boundary band
VALHALLA = "https://valhalla1.openstreetmap.de/sources_to_targets"
ROUTE = "https://valhalla1.openstreetmap.de/route"


def miles(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(h))


def main(gaz_path, out_path):
    rows = []
    with open(gaz_path, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            r = {k.strip(): v.strip() for k, v in r.items()}
            if r["USPS"] not in STATES:
                continue
            pt = (float(r["INTPTLAT"]), float(r["INTPTLONG"]))
            d = miles(ORIGIN, pt)
            if d <= RADIUS_MI:
                rows.append({"state": r["USPS"], "geoid": r["GEOID"], "name": r["NAME"],
                             "lat": pt[0], "lon": pt[1], "miles_straight": round(d, 1)})
    def ask(chunk):
        """Fill drive times for chunk; a 400 (a point Valhalla cannot route) splits it until the bad point is alone."""
        body = json.dumps({"sources": [{"lat": ORIGIN[0], "lon": ORIGIN[1]}],
                           "targets": [{"lat": r["lat"], "lon": r["lon"]} for r in chunk],
                           "costing": "auto", "units": "miles"}).encode()
        req = urllib.request.Request(VALHALLA, data=body, headers={"User-Agent": "venue-research/0.1", "Content-Type": "application/json"})
        time.sleep(1.2)
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                data = json.load(resp)
        except urllib.error.HTTPError as e:
            if e.code != 400:
                raise
            if len(chunk) == 1:
                chunk[0]["drive_min"] = chunk[0]["drive_miles"] = None
                print("unroutable:", chunk[0]["name"], chunk[0]["state"], e.read()[:120])
                return
            half = len(chunk) // 2
            ask(chunk[:half]); ask(chunk[half:])
            return
        cells = data["sources_to_targets"][0]
        if len(cells) != len(chunk):
            raise SystemExit(f"Valhalla returned {len(cells)} cells for {len(chunk)} targets")
        for c in cells:
            r = chunk[c["to_index"]]
            r["drive_min"] = None if c.get("time") is None else round(c["time"] / 60, 1)
            r["drive_miles"] = None if c.get("distance") is None else round(c["distance"], 1)

    # OSRM prefilter, in chunks the demo server accepts.
    for i in range(0, len(rows), 90):
        chunk = rows[i:i + 90]
        coords = ";".join(f"{lo},{la}" for la, lo in [ORIGIN] + [(r["lat"], r["lon"]) for r in chunk])
        with urllib.request.urlopen(urllib.request.Request(OSRM + coords + "?sources=0", headers={"User-Agent": "venue-research/0.1"}), timeout=60) as resp:
            d = json.load(resp)
        for r, sec in zip(chunk, d["durations"][0][1:]):
            r["osrm_min"] = None if sec is None else sec / 60
        time.sleep(1.5)
    rows = [r for r in rows if r["osrm_min"] is None or r["osrm_min"] <= PREFILTER_MIN]
    for r in rows:
        r.pop("osrm_min")
        r["drive_min"] = r["drive_miles"] = None
    near = [r for r in rows if r["miles_straight"] <= MATRIX_MI]
    for i in range(0, len(near), 45):
        ask(near[i:i + 45])
        print(f"matrix {min(i + 45, len(near))}/{len(near)}", flush=True)

    try:
        cache = json.load(open(CACHE))
    except FileNotFoundError:
        cache = {}
    todo = [r for r in rows if r["drive_min"] is None]

    def route(r):
        key = f'{r["lat"]},{r["lon"]}'
        if key in cache:
            return r, cache[key]
        body = json.dumps({"locations": [{"lat": ORIGIN[0], "lon": ORIGIN[1]}, {"lat": r["lat"], "lon": r["lon"]}],
                           "costing": "auto", "units": "miles"}).encode()
        req = urllib.request.Request(ROUTE, data=body, headers={"User-Agent": "venue-research/0.1", "Content-Type": "application/json"})
        time.sleep(0.5)
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                t = json.load(resp)["trip"]["summary"]
            return r, [round(t["time"] / 60, 1), round(t["length"], 1)]
        except urllib.error.HTTPError as e:
            if e.code != 400:
                raise
            print("unroutable:", r["name"], r["state"], e.read()[:120], flush=True)
            return r, [None, None]

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=2) as pool:  # two at a time: a volunteer-run server
        for n, (r, (mins, mi)) in enumerate(pool.map(route, todo), 1):
            cache[f'{r["lat"]},{r["lon"]}'] = [mins, mi]
            r["drive_min"], r["drive_miles"] = mins, mi
            if n % 25 == 0 or n == len(todo):
                print(f"route {n}/{len(todo)}", flush=True)
                json.dump(cache, open(CACHE, "w"))
    keep = sorted((r for r in rows if r["drive_min"] is not None and r["drive_min"] <= KEEP_MIN), key=lambda r: r["drive_min"])
    with open(out_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(keep[0]))
        w.writeheader(); w.writerows(keep)
    print(f"{len(rows)} places within {RADIUS_MI} mi; {len(keep)} within {KEEP_MIN} min; "
          f"{sum(r['drive_min'] <= 90 for r in keep)} within 90; {sum(r['drive_min'] is None for r in rows)} unroutable")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
