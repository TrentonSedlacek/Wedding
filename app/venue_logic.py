"""The dashboard's venue rules in Python, so the Streamlit app counts and prices places the same way.

Keep in step with the matching functions in dashboard/index.html (holdsClass, priceAt and the pool filter).
"""
import re

TYPES = {
    "event_venue": "Event venue", "barn_farm": "Barn or farm", "hotel": "Hotel", "restaurant_bar": "Restaurant or bar",
    "brewery_winery_distillery": "Brewery, winery or distillery", "country_golf_club": "Country or golf club",
    "museum_garden_zoo_historic": "Museum, garden or historic site", "church_chapel": "Church or chapel",
    "hall_fraternal": "Hall or lodge", "community_center_fairground_civic": "Community center or fairground",
    "park_shelter_lodge": "Park or shelter", "college": "College", "private_estate_rental": "Private estate or rental",
    "other": "Other",
}
CATER = {"in_house_only": "Their caterer only", "approved_list": "Approved caterers",
         "outside_allowed": "Your own caterer allowed", "none_provided": "Bring your own", "not_stated": "Not listed"}

NOT_DINNER = re.compile(r"lunch|breakfast|brunch|snack|appeti|hors|late.?night|kid|child|coffee|break\b|dessert|beverage|"
                        r"open bar|bar package|bartend|cash bar|hosted bar|drink|cake|tasting|add.?on|upgrade", re.I)
DINNER = re.compile(r"dinner|plated|buffet|package|wedding|entr[eé]e|family.style|duet|station|per guest", re.I)
PEAK = re.compile(r"\b(saturdays?|peak|prime|summer|june|july|august|september|october)\b|\bmay\s*(?:\d|[-–]|to\b|through\b)", re.I)


def other_max(v):
    m = max(v.get("standing") or 0, v.get("unlabeled") or 0)
    return m or None


def holds(v, guests):
    if v.get("seated") is not None and v["seated"] >= guests:
        return "seated"
    if (other_max(v) or 0) >= guests:
        return "maybe"
    if v.get("seated") is not None or other_max(v) is not None:
        return "no"
    return "unknown"


def price_at(v, guests):
    """Listed rental (Saturday or peak if stated) plus the cheapest dinner price per guest, or the food minimum, plus service."""
    items = [p for p in (v.get("prices") or []) if p and (p.get("low") or 0) > 0]
    text = lambda p: f"{p.get('quote') or ''} {p.get('when') or ''}"
    rentals = [p for p in items if p.get("item") == "rental" and p.get("unit") == "flat"]
    peak = [p for p in rentals if PEAK.search(text(p))]
    rental = min((p["low"] for p in (peak or rentals)), default=None)
    pps = [p for p in items if p.get("item") in ("per_person_food", "package_per_person") and p.get("unit") == "per_person"
           and p["low"] >= 10 and not NOT_DINNER.search(text(p))]
    dinner = [p for p in pps if p["item"] == "package_per_person" or DINNER.search(text(p))]
    pp = min((p["low"] for p in dinner), default=None) if dinner else min((p["low"] for p in pps if p["low"] >= 15), default=None)
    minimum = max((p["low"] for p in items if p.get("item") == "fb_minimum" and p.get("unit") == "flat"
                   and not re.search(r"\bbar\b|bartend", text(p), re.I)), default=None)
    svc = max((p["low"] for p in items if p.get("unit") == "percent" and 10 <= p["low"] <= 30
               and re.search(r"service|gratuit|admin|food and bev|f&b", text(p), re.I)), default=None)
    if pp is not None:
        total = (rental or 0) + max(pp * guests, minimum or 0) * (1 + (svc or 0) / 100)
        return {"total": total, "basis": "food", "rental": rental, "pp": pp, "minimum": minimum, "svc": svc, "peak": bool(peak)}
    if rental is not None:
        return {"total": rental, "basis": "rental", "rental": rental, "pp": None, "minimum": minimum, "svc": svc, "peak": bool(peak)}
    return None


def shown(v, scope, drive, kinds, catering):
    if v.get("status") != "operating" or v.get("dup_of"):
        return False
    if scope == "weddings" and v.get("weddings") != "yes":
        return False
    if kinds and v.get("type") not in kinds:
        return False
    if v.get("drive_fastest") is not None and v["drive_fastest"] > drive:
        return False
    if catering == "outside" and v.get("catering") not in ("outside_allowed", "none_provided"):
        return False
    if catering == "in_house_only" and v.get("catering") != "in_house_only":
        return False
    return True


def satellite_url(v):
    """Google Maps' satellite view at the place, only where its own street address was located."""
    if v.get("lat") is None or v.get("geo_basis") not in ("address", "zola"):
        return None
    return f"https://www.google.com/maps/@?api=1&map_action=map&center={v['lat']:.6f},{v['lon']:.6f}&zoom=18&basemap=satellite"
