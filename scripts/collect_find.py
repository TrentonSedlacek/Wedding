"""Saves one find workflow's agent results, labeled, to a JSON file.

The journal holds each agent's return value but not its label, so results
are matched to the workflow's own summary by key order, candidate count and
the first 240 characters of the notes.

Usage: collect_find.py JOURNAL WORKFLOW_OUTPUT OUT_JSON
"""
import json, sys


def main(journal, wf_out, out_path):
    res = [json.loads(l)["result"] for l in open(journal) if json.loads(l).get("type") == "result"]
    o = json.load(open(wf_out))
    summary = o["result"] if isinstance(o["result"], dict) else json.loads(o["result"])
    finds = [r for r in res if r and "candidates" in r]
    agents = []
    for s in summary["agents"]:
        hit = [r for r in finds if len(r["candidates"]) == s["candidates"] and (r.get("notes") or "")[:240] == s["notes"]]
        if len(hit) != 1:
            raise SystemExit(f"{s['key']}: {len(hit)} journal results match its summary")
        agents.append({"key": s["key"], **hit[0]})
    json.dump({"region": summary.get("region"), "agents": agents, "gaps": summary.get("gaps"), "logs": o.get("logs")},
              open(out_path, "w"), indent=1)
    print(out_path, sum(len(a["candidates"]) for a in agents), "rows from", len(agents), "agents")


if __name__ == "__main__":
    main(*sys.argv[1:4])
