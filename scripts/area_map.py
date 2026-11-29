"""Builds maps/area-map.html: the drive-time area, counties and towns.

Inputs: data/towns.csv, data/shade.json (scripts/shade.py) and the Census cartographic boundary
shapefiles (cb_2023_us_county_500k for assigning towns to counties,
cb_2023_us_county_20m and cb_2023_us_state_20m for drawing). Also writes the
county of each town back into data/towns.csv.
"""
import csv, json, math, sys
import shapefile
from shapely.geometry import Polygon
from shapely.ops import unary_union

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from towns import ORIGIN  # noqa: E402

STATES = {"31": "NE", "19": "IA", "29": "MO", "20": "KS", "46": "SD"}
W = 1000
LAT0, LON0 = ORIGIN
COS = math.cos(math.radians(LAT0))
SPAN_LON = 2.05  # degrees each side of the origin
K = W / (2 * SPAN_LON * COS)
SPAN_LAT = 1.45
H = round(2 * SPAN_LAT * K)
BANDS = [(30, "b1"), (60, "b2"), (90, "b3"), (100, "b4")]
LABELS = {"Lincoln city", "Fremont city", "Council Bluffs city", "Blair city", "Wahoo city",
          "Nebraska City city", "Plattsmouth city", "Seward city", "Columbus city", "Atlantic city", "Harlan city",
          "Red Oak city", "Shenandoah city", "Onawa city", "Missouri Valley city", "Auburn city", "Beatrice city",
          "Crete city", "Tekamah city", "West Point city", "Schuyler city", "David City city", "Denison city",
          "Glenwood city", "Clarinda city", "Ashland city", "Sioux City city", "Tecumseh city", "Falls City city",
          "Tarkio city", "Rock Port city", "Wayne city", "York city", "Malvern city", "Avoca city", "Logan city"}


def xy(lat, lon):
    return round((lon - LON0) * COS * K + W / 2, 1), round(-(lat - LAT0) * K + H / 2, 1)


def band(m):
    for lim, cls in BANDS:
        if m <= lim:
            return cls
    return None


def path_of(shape):
    parts = list(shape.parts) + [len(shape.points)]
    d = []
    for a, b in zip(parts, parts[1:]):
        pts, last = [], None
        for lon, lat in shape.points[a:b]:
            p = xy(lat, lon)
            if last is None or abs(p[0] - last[0]) + abs(p[1] - last[1]) >= 1.2:
                pts.append(p); last = p
        if len(pts) > 2:
            d.append("M" + "L".join(f"{x},{y}" for x, y in pts) + "Z")
    return "".join(d)


def in_view(bbox):
    lo1, la1, lo2, la2 = bbox
    return not (lo2 < LON0 - SPAN_LON - .3 or lo1 > LON0 + SPAN_LON + .3 or la2 < LAT0 - SPAN_LAT - .3 or la1 > LAT0 + SPAN_LAT + .3)


def contains(shape, lat, lon):
    parts = list(shape.parts) + [len(shape.points)]
    inside = False
    for a, b in zip(parts, parts[1:]):
        pts = shape.points[a:b]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
            if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
                inside = not inside
    return inside


def main(cb_dir, html_out):
    towns = list(csv.DictReader(open("data/towns.csv")))
    fine = shapefile.Reader(f"{cb_dir}/cb_2023_us_county_500k")
    cands = [(sr.shape, sr.record) for sr in fine.iterShapeRecords()
             if sr.record["STATEFP"] in STATES and in_view(sr.shape.bbox)]
    for t in towns:
        la, lo = float(t["lat"]), float(t["lon"])
        hit = [r for s, r in cands if s.bbox[0] <= lo <= s.bbox[2] and s.bbox[1] <= la <= s.bbox[3] and contains(s, la, lo)]
        t["county"] = hit[0]["NAME"] + " County" if hit else ""
    with open("data/towns.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(towns[0]))
        w.writeheader(); w.writerows(towns)

    coarse = shapefile.Reader(f"{cb_dir}/cb_2023_us_county_20m")
    counties = "".join(path_of(sr.shape) for sr in coarse.iterShapeRecords()
                       if sr.record["STATEFP"] in STATES and in_view(sr.shape.bbox))
    st = shapefile.Reader(f"{cb_dir}/cb_2023_us_state_20m")
    states = "".join(path_of(sr.shape) for sr in st.iterShapeRecords() if sr.record["STATEFP"] in STATES)

    shade = json.load(open("data/shade.json"))
    # The 90 and 100 minute areas are unions of 36 overlapping areas each, so
    # merge and simplify them (about 0.6 miles) before drawing.
    cells = {}
    for mins, cls in BANDS:
        shape = unary_union([Polygon(r).buffer(0) for r in shade[str(mins)] if len(r) > 3]).simplify(0.008)
        polys = list(shape.geoms) if shape.geom_type == "MultiPolygon" else [shape]
        d = []
        for poly in polys:
            for ring in [poly.exterior, *poly.interiors]:
                pts_ = [xy(lat, lon) for lon, lat in ring.coords]
                if len(pts_) > 3:
                    d.append("M" + "L".join(f"{round(x)},{round(y)}" for x, y in pts_) + "Z")
        cells[cls] = "".join(d)

    pts = []
    for t in towns:
        m = float(t["drive_min"])
        x, y = xy(float(t["lat"]), float(t["lon"]))
        name = t["name"].rsplit(" ", 1)[0] if t["name"].split()[-1] in ("city", "village", "town", "CDP") else t["name"]
        pts.append({"n": name, "s": t["state"], "c": t["county"], "m": m, "mi": float(t["drive_miles"]),
                    "x": x, "y": y, "b": band(m), "l": t["name"] in LABELS, "cdp": t["name"].endswith("CDP")})
    ox, oy = xy(LAT0, LON0)

    by_county = {}
    for p in pts:
        if p["m"] <= 90:
            k = (p["c"], p["s"])
            by_county.setdefault(k, []).append(p["m"])
    county_rows = sorted(({"c": c, "s": s, "n": len(v), "lo": min(v), "hi": max(v)} for (c, s), v in by_county.items()),
                         key=lambda r: r["lo"])
    data = {"W": W, "H": H, "ox": ox, "oy": oy, "towns": pts, "counties": county_rows,
            "cells": cells, "countyPath": counties, "statePath": states,
            "stateLabels": [dict(zip("txy", (n, *xy(la, lo)))) for n, la, lo in
                            [("NEBRASKA", 41.95, -97.55), ("IOWA", 42.0, -94.75), ("MISSOURI", 40.15, -94.75), ("KANSAS", 39.98, -96.9)]]}
    tpl = open(__file__.rsplit("/", 1)[0] + "/area_map_template.html").read()
    open(html_out, "w").write(tpl.replace("/*DATA*/null", json.dumps(data, separators=(",", ":"))))
    print("towns", len(pts), "within 90:", sum(p["m"] <= 90 for p in pts), "counties within 90:", len(county_rows),
          "no county:", sum(not p["c"] for p in pts))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
