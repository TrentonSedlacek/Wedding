"""Gives every merged candidate a stable id and a details tier, and writes batch files.

Ids are assigned once and kept in data/venues-seed.csv; a rerun gives a
merged place the id of the earlier place it shares the most member names
with, and numbers new places after the highest id. Deep tier: anything that says it hosts weddings, anything Zola
lists, and every event venue, barn or golf club. Light tier: the rest.
Each batch file lists the places one agent reads, so the workflow call
carries file paths instead of the whole list.

Usage: seed.py BATCH_DIR DEEP_BATCH LIGHT_BATCH
"""
import csv, os, re, sys

DEEP_CATS = {"event_venue", "barn_farm", "country_golf_club"}


def main(batch_dir, deep_n, light_n):
    cands = list(csv.DictReader(open("data/candidates.csv")))
    try:
        old = list(csv.DictReader(open("data/venues-seed.csv")))
    except FileNotFoundError:
        old = []
    # A merged place keeps its id when it shares a member name with an earlier place in the same town, so a rerun of
    # the merge that splits or regroups clusters does not orphan details already read. The cluster with the most
    # names in common gets the id; anything left gets a new one.
    members = lambda r: {x.strip().lower() for x in r["names"].split(" | ")}
    by_town = {}
    for o in old:
        by_town.setdefault((o["town"], o["state"]), []).append(o)
    n = max([int(o["id"][1:]) for o in old] or [0])
    claimed, rows, ids = set(), [], {}
    scored = sorted(((len(members(c) & members(o)), i, o["id"]) for i, c in enumerate(cands)
                     for o in by_town.get((c["town"], c["state"]), []) if members(c) & members(o)), reverse=True)
    for _, i, oid in scored:
        if i not in ids and oid not in claimed:
            ids[i] = oid; claimed.add(oid)
    for i, c in enumerate(cands):
        if i not in ids:
            n += 1
            ids[i] = f"v{n:04d}"
        tier = "deep" if (c["markets_weddings"] == "yes" or c["category"] in DEEP_CATS or "zola" in c["sources"].split(";")) else "light"
        rows.append({"id": ids[i], "tier": tier, **c})
    new_ids = [r["id"] for r in rows if r["id"] not in {o["id"] for o in old}]
    print("new places:", len(new_ids), "ids kept:", len(claimed), "earlier ids no longer used:", len({o["id"] for o in old} - claimed))
    with open("data/venues-seed.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    os.makedirs(batch_dir, exist_ok=True)
    for tier, size in (("deep", int(deep_n)), ("light", int(light_n))):
        vs = [r for r in rows if r["tier"] == tier]
        for b in range(0, len(vs), size):
            lines = [f"- {v['id']}: {v['name']}, {v['town']}, {v['state']} (found as {v['category'] or 'a venue'}"
                     + (f"; website {v['website']}" if v["website"] else "") + (f"; address {v['address']}" if v["address"] else "")
                     + f"; seen at {' '.join(v['evidence'].split(' ')[:2])})" for v in vs[b:b + size]]
            open(f"{batch_dir}/{tier}-{b // size + 1:03d}.md", "w").write("\n".join(lines) + "\n")
        print(tier, len(vs), "places,", -(-len(vs) // size), "batches")


if __name__ == "__main__":
    main(*sys.argv[1:4])
