"""Drive-time areas for the map, written to data/shade.json.

The public Valhalla isochrone stops at 60 minutes. Any drive longer than an
hour crosses the 60-minute edge, so the 90-minute area is the union of
30-minute areas drawn from points on that edge (and 100 minutes from
40-minute areas). The edge is sampled at the farthest vertex in each 10
degree sector around the origin, which picks up the tips the highways push
out. Sampling can only miss ground, so the outer areas read slightly small
between samples; the town dots on the map are routed one by one and do not
depend on this.
"""
import json, math, sys, time, urllib.request

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from towns import ORIGIN  # noqa: E402

URL = "https://valhalla1.openstreetmap.de/isochrone"
SECTORS = 36


def iso(lat, lon, minutes):
    body = json.dumps({"locations": [{"lat": lat, "lon": lon}], "costing": "auto",
                       "contours": [{"time": m} for m in minutes], "polygons": True, "generalize": 120}).encode()
    req = urllib.request.Request(URL, data=body, headers={"User-Agent": "venue-research/0.1", "Content-Type": "application/json"})
    time.sleep(1.0)
    with urllib.request.urlopen(req, timeout=120) as resp:
        return {f["properties"]["contour"]: f["geometry"] for f in json.load(resp)["features"]}


def rings(geom):
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    return [ring for poly in polys for ring in poly]


def main(out_path):
    base = iso(*ORIGIN, [30, 60])
    best = {}
    for ring in rings(base[60]):
        for lon, lat in ring:
            dx, dy = (lon - ORIGIN[1]) * math.cos(math.radians(ORIGIN[0])), lat - ORIGIN[0]
            sector, dist = int((math.degrees(math.atan2(dy, dx)) % 360) // (360 / SECTORS)), math.hypot(dx, dy)
            if dist > best.get(sector, (0, None))[0]:
                best[sector] = (dist, (lat, lon))
    out = {"30": rings(base[30]), "60": rings(base[60]), "90": [], "100": [], "seeds": []}
    for n, (_, (lat, lon)) in enumerate(sorted(best.values()), 1):
        g = iso(lat, lon, [30, 40])
        out["90"] += rings(g[30]); out["100"] += rings(g[40]); out["seeds"].append([lat, lon])
        print(f"seed {n}/{len(best)}", flush=True)
    json.dump(out, open(out_path, "w"))


if __name__ == "__main__":
    main(sys.argv[1])
