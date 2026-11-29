"""Drive minutes from the origin to a grid of points, for shading the map.

The public Valhalla isochrone stops at 60 minutes, so the 90-minute area is
drawn from a grid instead: every point within the matrix's 150 km limit, in
chunks, written to data/grid.csv. A point Valhalla cannot reach (a river,
no road nearby) is left blank. Points past 92 miles are not asked: nothing
there is within 90 minutes.
"""
import csv, json, math, sys, time, urllib.error, urllib.request

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from towns import ORIGIN, miles  # noqa: E402

URL = "https://valhalla1.openstreetmap.de/sources_to_targets"
STEP = 0.06  # degrees latitude; longitude step is scaled to keep cells square on the ground
MAX_MI = 92


def ask(pts):
    body = json.dumps({"sources": [{"lat": ORIGIN[0], "lon": ORIGIN[1]}],
                       "targets": [{"lat": la, "lon": lo} for la, lo in pts],
                       "costing": "auto", "units": "miles"}).encode()
    req = urllib.request.Request(URL, data=body, headers={"User-Agent": "venue-research/0.1", "Content-Type": "application/json"})
    time.sleep(1.2)
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            cells = json.load(resp)["sources_to_targets"][0]
    except urllib.error.HTTPError as e:
        if e.code != 400 or len(pts) == 1:
            if e.code == 400:
                return [None]
            raise
        h = len(pts) // 2
        return ask(pts[:h]) + ask(pts[h:])
    out = [None] * len(pts)
    for c in cells:
        out[c["to_index"]] = None if c.get("time") is None else round(c["time"] / 60, 1)
    return out


def main(out_path):
    lon_step = STEP / math.cos(math.radians(ORIGIN[0]))
    pts = []
    n = int(MAX_MI / 69 / STEP) + 2
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):  # lon_step spans the same ground distance as STEP
            p = (round(ORIGIN[0] + i * STEP, 4), round(ORIGIN[1] + j * lon_step, 4))
            if miles(ORIGIN, p) <= MAX_MI:
                pts.append(p)
    rows = []
    for k in range(0, len(pts), 45):
        chunk = pts[k:k + 45]
        rows += [{"lat": la, "lon": lo, "drive_min": t} for (la, lo), t in zip(chunk, ask(chunk))]
        print(f"grid {min(k + 45, len(pts))}/{len(pts)}", flush=True)
    with open(out_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["lat", "lon", "drive_min"])
        w.writeheader(); w.writerows(rows)
    print(f"{len(rows)} points, {sum(r['drive_min'] is None for r in rows)} unreachable, step {STEP} deg lat")


if __name__ == "__main__":
    main(sys.argv[1])
