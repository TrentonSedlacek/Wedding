"""Drive times to every town from two more routing engines, to check agreement.

Valhalla's times are already in data/towns.csv. This adds OSRM (the
project-osrm.org demo; routing.openstreetmap.de runs the same car profile
and gave identical answers, so it is not a separate source) and BRouter
(brouter.de, profile car-fast). All three route on OpenStreetMap roads, so
they share road data and differ in how fast they assume each road is
driven. Writes data/drive_engines.csv. With --bench ORIGIN_LAT ORIGIN_LON
TOWNS... it routes from another origin to named towns instead, for
comparison with published times quoted from downtown Omaha.
"""
import csv, json, sys, time, urllib.error, urllib.request

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from towns import ORIGIN  # noqa: E402

UA = {"User-Agent": "venue-research/0.1"}
CACHE = "data/route_cache_engines.json"


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as resp:
        return json.load(resp)


def osrm_table(origin, pts):
    out = []
    for i in range(0, len(pts), 90):
        chunk = pts[i:i + 90]
        coords = ";".join(f"{lo},{la}" for la, lo in [origin] + chunk)
        d = get(f"https://router.project-osrm.org/table/v1/driving/{coords}?sources=0&annotations=duration,distance")
        out += [(None if s is None else round(s / 60, 1), None if m is None else round(m / 1609.34, 1))
                for s, m in zip(d["durations"][0][1:], d["distances"][0][1:])]
        time.sleep(1.5)
    return out


def brouter(origin, pt, cache):
    key = f"{origin[0]},{origin[1]}>{pt[0]},{pt[1]}"
    if key not in cache:
        time.sleep(1.0)  # a privately run server: one request at a time
        try:
            p = get(f"https://brouter.de/brouter?lonlats={origin[1]},{origin[0]}|{pt[1]},{pt[0]}"
                    "&profile=car-fast&alternativeidx=0&format=geojson")["features"][0]["properties"]
        except urllib.error.HTTPError as e:
            if e.code != 400:
                raise
            # BRouter answers 400 when a point sits too far from a road it routes; the town keeps the other two engines.
            print("brouter could not route", pt, e.read()[:120], flush=True)
            return [None, None]
        cache[key] = [round(int(p["total-time"]) / 60, 1), round(int(p["track-length"]) / 1609.34, 1)]
    return cache[key]


def main():
    try:
        cache = json.load(open(CACHE))
    except FileNotFoundError:
        cache = {}
    towns = list(csv.DictReader(open("data/towns.csv")))
    if sys.argv[1:2] == ["--bench"]:
        origin = (float(sys.argv[2]), float(sys.argv[3]))
        want = set(sys.argv[4:])
        towns = [t for t in towns if f'{t["name"]}|{t["state"]}' in want]
        out_path = "data/bench_engines.csv"
    else:
        origin, out_path = ORIGIN, "data/drive_engines.csv"
    pts = [(float(t["lat"]), float(t["lon"])) for t in towns]
    osrm = osrm_table(origin, pts)
    rows = []
    for n, (t, pt, (om, omi)) in enumerate(zip(towns, pts, osrm), 1):
        bm, bmi = brouter(origin, pt, cache)
        rows.append({"geoid": t["geoid"], "name": t["name"], "state": t["state"],
                     "osrm_min": om, "osrm_miles": omi, "brouter_min": bm, "brouter_miles": bmi})
        if n % 25 == 0 or n == len(towns):
            json.dump(cache, open(CACHE, "w"))
            print(f"brouter {n}/{len(towns)}", flush=True)
    if out_path.endswith("bench_engines.csv"):
        # Valhalla from the same origin, so all three share it.
        for r, pt in zip(rows, pts):
            body = json.dumps({"locations": [{"lat": origin[0], "lon": origin[1]}, {"lat": pt[0], "lon": pt[1]}],
                               "costing": "auto", "units": "miles"}).encode()
            req = urllib.request.Request("https://valhalla1.openstreetmap.de/route", data=body,
                                         headers={**UA, "Content-Type": "application/json"})
            time.sleep(1.0)
            with urllib.request.urlopen(req, timeout=90) as resp:
                s = json.load(resp)["trip"]["summary"]
            r["valhalla_min"], r["valhalla_miles"] = round(s["time"] / 60, 1), round(s["length"], 1)
    with open(out_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)


if __name__ == "__main__":
    main()
