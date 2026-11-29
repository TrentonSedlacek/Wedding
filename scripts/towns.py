"""Every Census place (town or CDP) within a drive-time limit of the origin.

Reads the Census Gazetteer place file, keeps places within a straight-line
radius, asks the public Valhalla server (FOSSGIS, valhalla1.openstreetmap.de) for
driving minutes from the origin, and writes data/towns.csv. Valhalla's times
run close to typical no-traffic estimates (Lincoln 58 min); the OSRM demo
read 66 for Lincoln and 97 for Columbus against Valhalla's 76, so OSRM is not
used. The public server takes small matrices only, so destinations go in
chunks with a pause between.
"""
import csv, json, math, sys, time, urllib.error, urllib.request

ORIGIN = (41.2588, -96.0272)  # 72nd St and Dodge St, Omaha
STATES = {"NE", "IA", "MO", "KS", "SD"}
RADIUS_MI = 130
KEEP_MIN = 100  # 90-minute limit plus a 10-minute boundary band
VALHALLA = "https://valhalla1.openstreetmap.de/sources_to_targets"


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

    for i in range(0, len(rows), 45):
        ask(rows[i:i + 45])
    keep = sorted((r for r in rows if r["drive_min"] is not None and r["drive_min"] <= KEEP_MIN), key=lambda r: r["drive_min"])
    with open(out_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(keep[0]))
        w.writeheader(); w.writerows(keep)
    print(f"{len(rows)} places within {RADIUS_MI} mi; {len(keep)} within {KEEP_MIN} min; "
          f"{sum(r['drive_min'] <= 90 for r in keep)} within 90; {sum(r['drive_min'] is None for r in rows)} unroutable")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
