"""Builds the dashboard's data file, dashboard/venues.json, one row per place.

Joins the seed list, the details readings (data/sources/details.json), the
venue locations and drive times (data/venue_geo.csv) and the find sources.
Every figure keeps the quote and link it was read from, so the page can show
where a number came from. Capacity for "holds X guests" is the seated figure;
a place that states only a standing or unlabeled maximum is kept apart, as
the plan says. A second pass marks likely duplicates the name merge missed
(dup_of): the same website domain or street address in one town, with a
word of the name in common, and the page leaves them
out of every count.
"""
import csv, json, re, sys
from urllib.parse import urlparse


sys.path.insert(0, __file__.rsplit("/", 1)[0])
from merge import words  # noqa: E402


EXTRA = {"state", "recreation", "area", "sra", "lake", "lakes", "view", "venue", "venues", "community", "senior",
         "village", "city", "facility", "a", "in", "on", "for", "visit", "rentals", "rental"}


def core(name, town):
    return words(name, town) - EXTRA


def alike(a, b):
    """Both names reduce to nothing but generic words, or half their distinctive words are shared."""
    if not a and not b:
        return True
    return bool(a and b) and len(a & b) / len(a | b) >= 0.5


# A listing link must be about the place itself: a directory's page for that venue, never a list of venues, a
# search, a map or a form. Evidence URLs from the find step include all of those.
NOT_A_LISTING = re.compile(r"jotform|mapquest|topoquest|wikipedia|google\.|bing\.|duckduckgo|/search|[?&]q=|/c/|find-venues|"
                           r"/near/|/types/|/wedding-venues/?$|/wedding-venues/[a-z-]+/[a-z-]+/?$|/[a-z-]+-ne/wedding-venues|"
                           r"reception-venues-|/venues/?$|/list|/category/|/tag/", re.I)


def venue_listings(urls, name, town, website):
    keep = []
    name_words = {w for w in core(name, town) if len(w) >= 4}
    for u in urls:
        if not u.startswith("http") or NOT_A_LISTING.search(u) or (website and domain(u) and domain(u) == domain(website)):
            continue
        path = urlparse(u).path.lower()
        # A venue page names the place in its path or carries the site's id for it.
        if any(w in path for w in name_words) or re.search(r"\d{4,}|/biz/|/venue/|/r/", path):
            keep.append(u)
    return keep[:3]


def clip(s, n=220):
    s = (s or "").strip()
    return s if len(s) <= n else s[:n - 1] + "…"


def num(v):
    try:
        return None if v in (None, "", "None") else float(v)
    except ValueError:
        return None


def domain(url):
    try:
        h = urlparse(url if "://" in (url or "") else "https://" + (url or "")).hostname or ""
    except ValueError:
        return ""
    h = h.lower().removeprefix("www.")
    # Shared hosts say nothing about which place a page is for.
    shared = ("facebook.com", "instagram.com", "lincoln.ne.gov", "zola.com", "theknot.com", "weddingwire.com",
              "eventective.com", "cvent.com", "google.com", "sites.google.com", "wixsite.com", "squarespace.com",
              "marriott.com", "hilton.com", "ihg.com", "hyatt.com", "choicehotels.com", "wyndhamhotels.com",
              "bestwestern.com", "radissonhotels.com", "opentable.com", "yelp.com", "tripadvisor.com", "peerspace.com")
    return "" if not h or any(h == s or h.endswith("." + s) for s in shared) else h


def main():
    seed = list(csv.DictReader(open("data/venues-seed.csv")))
    # Official links found by the website pass for wedding places that had only a directory listing.
    try:
        found_sites = {x["id"]: x for x in json.load(open("data/sources/websites.json"))}
    except FileNotFoundError:
        found_sites = {}
    det = json.load(open("data/sources/details.json"))
    geo = {g["id"]: g for g in csv.DictReader(open("data/venue_geo.csv"))}
    rows = []
    for s in seed:
        m = det["main"].get(s["id"]) or {}
        c = m.get("capacity") or {}
        seconds = det["prices"].get(s["id"], [])
        seen, prices = set(), []
        for p in (m.get("prices") or []) + [p for x in seconds for p in x.get("prices") or []]:
            k = (p.get("item"), p.get("low"), p.get("high"), p.get("unit"))
            if k in seen or p.get("low") is None:
                continue
            seen.add(k)
            prices.append({"item": p.get("item"), "low": p.get("low"), "high": p.get("high"), "unit": p.get("unit"),
                           "when": clip(p.get("when"), 80), "quote": clip(p.get("quote")), "url": p.get("url", "")})
        cat = (m.get("catering") or {})
        if cat.get("policy") in (None, "not_stated"):
            cat = next((x["catering"] for x in seconds if (x.get("catering") or {}).get("policy") not in (None, "not_stated")), cat)
        other = {o["field"]: {"value": clip(o.get("value"), 160), "quote": clip(o.get("quote")), "url": o.get("url", "")}
                 for o in m.get("other") or [] if o.get("field") != "other"}
        best = max(m.get("ratings") or [{}], key=lambda r: r.get("count") or 0)
        g = geo.get(s["id"], {})
        seated, standing, unl = c.get("seated_max"), c.get("standing_max"), c.get("unlabeled_max")
        rows.append({
            "id": s["id"], "name": m.get("official_name") or s["name"], "town": s["town"], "state": s["state"],
            "county": s["county"], "tier": s["tier"], "read": bool(m), "status": m.get("status", "not_read"),
            "type": m.get("type") or s["category"] or "other", "weddings": m.get("markets_weddings") or s["markets_weddings"],
            "website": m.get("website", "") if str(m.get("website", "")).startswith("http") else
                       (found_sites.get(s["id"], {}).get("website") or ""),
            "website_kind": "own_site" if str(m.get("website", "")).startswith("http") else found_sites.get(s["id"], {}).get("kind", ""),
            "listings": venue_listings(list(dict.fromkeys(s["evidence"].split())), m.get("official_name") or s["name"], s["town"],
                                       m.get("website", "")),
            # Where the place was first seen, kept as the last-resort link for a place with no site or venue page.
            "found_at": next((u for u in s["evidence"].split() if u.startswith("http")), ""),
            "address": m.get("address", ""),
            "lat": num(g.get("lat")), "lon": num(g.get("lon")), "geo_basis": g.get("geo_basis", ""),
            "drive_median": num(g.get("median_min")), "drive_fastest": num(g.get("min_min")),
            "drive_valhalla": num(g.get("valhalla_min")), "drive_osrm": num(g.get("osrm_min")), "drive_brouter": num(g.get("brouter_min")),
            "seated": seated, "standing": standing, "ceremony": c.get("ceremony_max"), "unlabeled": unl,
            "min_guests": c.get("min_guests"),
            "biggest_any": max([v for v in (seated, standing, unl, c.get("ceremony_max")) if v] or [None], key=lambda v: v or 0),
            "spaces": [{"name": clip(sp.get("name"), 80), "setting": sp.get("setting"), "seated": sp.get("seated"),
                        "standing": sp.get("standing"), "ceremony": sp.get("ceremony"), "unlabeled": sp.get("unlabeled_max"),
                        "quote": clip(sp.get("quote")), "url": sp.get("url", "")} for sp in c.get("spaces") or []],
            "catering": cat.get("policy") or "not_stated", "catering_quote": clip(cat.get("quote")), "catering_url": cat.get("url", ""),
            "alcohol": (m.get("alcohol") or {}).get("policy") or "not_stated",
            "prices": prices,
            "rating": best.get("rating"), "rating_count": best.get("count"), "rating_source": best.get("source", ""),
            "rating_url": best.get("url", ""),
            "air_conditioning": other.get("air_conditioning"), "accessibility": other.get("accessibility"),
            "lgbtq": other.get("lgbtq_affirming"), "ceremony_on_site": other.get("ceremony_on_site"),
            "rain_plan": other.get("rain_plan"), "lodging": other.get("lodging"), "end_time": other.get("end_time"),
            "booking_window": other.get("booking_window"),
            "found_by": s["sources"], "notes": clip(m.get("notes"), 300), "dup_of": None})
    # Second merge: the same website domain, street address or distinctive name in one town, between places of
    # the same kind (a church and its social hall share an address but are different rooms). Of a matching group,
    # the record with the most stated figures stays and the others point to it.
    def richness(r):
        return sum(r[k] is not None for k in ("seated", "standing", "unlabeled", "ceremony")) * 3 + len(r["prices"]) + bool(r["website"])

    def keys_of(r):
        ks = [("n", " ".join(sorted(core(r["name"], r["town"]))), r["town"], r["type"])] if core(r["name"], r["town"]) else []
        d = domain(r["website"])
        if d:
            ks.append(("d", d, r["town"], r["type"]))
        street = re.sub(r"[^a-z0-9 ]", "", (r["address"] or "").lower().split(",")[0]).strip()
        if re.match(r"\d+ \w", street):
            ks.append(("a", street, r["town"], r["type"]))
        return ks

    live = [r for r in rows if r["read"] and r["status"] == "operating"]
    groups, owner = [], {}
    for r in live:
        mine = core(r["name"], r["town"])
        hit = None
        for k in keys_of(r):
            g = owner.get(k)
            if g is not None and any(alike(mine, core(o["name"], o["town"])) for o in groups[g]):
                hit = g; break
        if hit is None:
            groups.append([r]); hit = len(groups) - 1
        else:
            groups[hit].append(r)
        for k in keys_of(r):
            owner.setdefault(k, hit)
    for g in groups:
        if len(g) > 1:
            keep = max(g, key=richness)
            for r in g:
                if r is not keep:
                    r["dup_of"] = keep["id"]
    import os
    os.makedirs("dashboard", exist_ok=True)
    json.dump(rows, open("dashboard/venues.json", "w"), separators=(",", ":"))
    live = [r for r in rows if r["status"] == "operating" and not r["dup_of"]]
    print(f"{len(rows)} rows; operating and not duplicate {len(live)}; likely duplicates {sum(bool(r['dup_of']) for r in rows)}; "
          f"size {os.path.getsize('dashboard/venues.json') // 1024} KB")


if __name__ == "__main__":
    main()
