"""Builds the dashboard's map shapes and coverage table.

dashboard/counties.json: GeoJSON of the counties with a town in the
60-minute scope and their neighbors, simplified, from the Census 2023
cartographic boundaries (20m), plus the origin point.
dashboard/coverage.json: one row per county in scope: towns, places found,
places read, operating, with a seated figure, with any capacity; and one row
per site the find and details agents reported as blocked, with how often.

Usage: dashboard_extras.py CB_DIR
"""
import collections, csv, glob, json, re, sys
import shapefile
from shapely.geometry import shape, mapping

FIPS = {"31": "NE", "19": "IA", "29": "MO", "20": "KS"}


def main(cb_dir):
    towns = list(csv.DictReader(open("data/towns.csv")))
    scope = {(t["county"], t["state"]) for t in towns if t["verdict60"] != "out"}
    feats = []
    for sr in shapefile.Reader(f"{cb_dir}/cb_2023_us_county_20m").iterShapeRecords():
        st = FIPS.get(sr.record["STATEFP"])
        if not st:
            continue
        lo1, la1, lo2, la2 = sr.shape.bbox
        if lo2 < -97.6 or lo1 > -94.6 or la2 < 40.2 or la1 > 42.3:
            continue
        geom = shape(sr.shape.__geo_interface__).simplify(0.004)
        name = sr.record["NAME"] + " County"
        feats.append({"type": "Feature", "properties": {"county": name, "state": st, "in_scope": (name, st) in scope},
                      "geometry": json.loads(json.dumps(mapping(geom), default=list))})
    json.dump({"type": "FeatureCollection", "features": feats,
               "origin": {"name": "72nd and Dodge", "lat": 41.2588, "lon": -96.0272}},
              open("dashboard/counties.json", "w"), separators=(",", ":"))
    venues = json.load(open("dashboard/venues.json"))
    rows = []
    for county, st in sorted(scope):
        vs = [v for v in venues if v["county"] == county and v["state"] == st and not v["dup_of"]]
        op = [v for v in vs if v["status"] == "operating"]
        rows.append({"kind": "county", "name": f"{county}, {st}",
                     "towns": sum(1 for t in towns if t["county"] == county and t["state"] == st and t["verdict60"] != "out"),
                     "found": len(vs), "read": sum(v["read"] for v in vs), "operating": len(op),
                     "with_seated": sum(v["seated"] is not None for v in op),
                     "with_any_capacity": sum(v["biggest_any"] is not None for v in op)})
    blocked = collections.Counter()
    for path in glob.glob("data/sources/find-*.json"):
        for a in json.load(open(path))["agents"]:
            for b in a.get("blocked") or []:
                host = re.search(r"([a-z0-9-]+\.)+(com|org|gov|net|us|edu)", b.lower())
                if host:
                    blocked[host.group(0).removeprefix("www.")] += 1
    rows += [{"kind": "blocked", "name": h, "times": n} for h, n in blocked.most_common(25)]
    json.dump(rows, open("dashboard/coverage.json", "w"), separators=(",", ":"))
    print(len(feats), "county shapes;", len(scope), "counties in scope;", len(blocked), "blocked hosts")


if __name__ == "__main__":
    main(sys.argv[1])
