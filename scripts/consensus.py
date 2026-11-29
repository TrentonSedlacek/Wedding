"""Adds the other engines' times and a consensus to data/towns.csv.

Three engines route every town (Valhalla in towns.py, OSRM and BRouter in
engines.py). Against published Omaha drive times (data/benchmarks_web.csv,
mostly calculator sites read from search snippets, Nov 29 2026), Valhalla
ran a median 6 minutes fast and OSRM 3.5 slow; BRouter sat closest. No one
engine is trusted: a town's time is the median of the three, and a town is
"split" when the engines fall on both sides of the limit.
"""
import csv, statistics

LIMIT = 90


def main():
    towns = list(csv.DictReader(open("data/towns.csv")))
    eng = {r["geoid"]: r for r in csv.DictReader(open("data/drive_engines.csv"))}
    for t in towns:
        e = eng[t["geoid"]]
        t["valhalla_min"] = t.pop("drive_min", t.get("valhalla_min"))
        t["valhalla_miles"] = t.pop("drive_miles", t.get("valhalla_miles"))
        t["osrm_min"], t["brouter_min"] = e["osrm_min"], e["brouter_min"]
        times = [float(t[k]) for k in ("valhalla_min", "osrm_min", "brouter_min") if t[k] not in ("", None, "None")]
        t["median_min"] = round(statistics.median(times), 1)
        t["verdict"] = "in" if max(times) <= LIMIT else "out" if min(times) > LIMIT else "split"
        # The search scope since Nov 29: within 60 minutes by at least one engine (Kim's ask); 90 is kept for later.
        t["verdict60"] = "in" if max(times) <= 60 else "out" if min(times) > 60 else "split"
    with open("data/towns.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(towns[0]))
        w.writeheader(); w.writerows(towns)
    n = lambda f: sum(1 for t in towns if f(t))
    print(f"all three within {LIMIT}: {n(lambda t: t['verdict'] == 'in')}; median within: "
          f"{n(lambda t: t['median_min'] <= LIMIT)}; any within: {n(lambda t: t['verdict'] != 'out')}; "
          f"split: {n(lambda t: t['verdict'] == 'split')}")


if __name__ == "__main__":
    main()
