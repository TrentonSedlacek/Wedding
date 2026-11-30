"""Wedding venues near Omaha on a satellite map.

Run from the repo root:  pip install -r app/requirements.txt  then  streamlit run app/streamlit_app.py
Reads dashboard/venues.json, the same file the dashboard uses, so the two agree.
"""
import html
import json
from pathlib import Path

import folium
import pandas as pd
import streamlit as st
from folium.plugins import Fullscreen, LocateControl
from streamlit_folium import st_folium

from venue_logic import CATER, TYPES, holds, other_max, price_at, satellite_url, shown

ORIGIN = (41.2588, -96.0272)
DATA = Path(__file__).resolve().parent.parent / "dashboard" / "venues.json"
COLORS = {"seated": "#2e7d32", "maybe": "#e08a00", "no": "#9e9e9e", "unknown": "#ffffff"}
FIT_LABEL = {"seated": "Seats the guests", "maybe": "Might fit (a maximum, not seated)", "no": "Too small", "unknown": "Size not listed"}
BASEMAPS = {
    "Satellite": ("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
                  "Tiles &copy; Esri &mdash; Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community"),
    "Street map": ("https://tile.openstreetmap.org/{z}/{x}/{y}.png", "&copy; OpenStreetMap contributors"),
}
LABELS = ("https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}",
          "Labels &copy; Esri")

st.set_page_config(page_title="Wedding venues near Omaha", layout="wide")


@st.cache_data
def load():
    return json.loads(DATA.read_text())


def money(v):
    return "" if v is None else f"${v:,.0f}"


venues = load()

with st.sidebar:
    st.header("Filters")
    guests = st.number_input("Guests", min_value=1, max_value=2000, value=150, step=10)
    scope = st.radio("Show", ["weddings", "private"], format_func=lambda s: "Wedding venues" if s == "weddings" else "Everything that rents space")
    drive = st.select_slider("Drive from 72nd and Dodge", options=[30, 45, 60], value=60, format_func=lambda m: f"Within {m} min")
    with st.expander("More filters"):
        present = sorted({v["type"] for v in venues if v.get("status") == "operating"}, key=lambda k: TYPES.get(k, k))
        kinds = st.multiselect("Kind of place", present, format_func=lambda k: TYPES.get(k, k))
        catering = st.selectbox("Catering", ["", "outside", "in_house_only"],
                                format_func=lambda c: {"": "Any", "outside": "Can bring your own caterer", "in_house_only": "Their caterer only"}[c])
        only_fit = st.checkbox("Only places that fit")
    basemap = st.radio("Map", list(BASEMAPS), horizontal=True)
    labels = basemap == "Satellite" and st.checkbox("Town and road labels", value=True)

pool = [v for v in venues if shown(v, scope, drive, kinds, catering)]
for v in pool:
    v["_fit"] = holds(v, guests)
    v["_price"] = price_at(v, guests)

st.title("Wedding venues near Omaha")
counts = {k: sum(v["_fit"] == k for v in pool) for k in COLORS}
c1, c2, c3, c4 = st.columns(4)
c1.metric(f"Seat {guests:,} for dinner", counts["seated"])
c2.metric("Might fit", counts["maybe"], help="They list a maximum that high, not a seated number.")
c3.metric("Too small", counts["no"])
c4.metric("Size not listed", counts["unknown"])

on_map = [v for v in pool if v.get("lat") is not None and (not only_fit or v["_fit"] in ("seated", "maybe"))]
fmap = folium.Map(location=ORIGIN, zoom_start=9, tiles=None, control_scale=True, prefer_canvas=True)
folium.TileLayer(BASEMAPS[basemap][0], attr=BASEMAPS[basemap][1], name=basemap, max_zoom=19).add_to(fmap)
if labels:
    folium.TileLayer(LABELS[0], attr=LABELS[1], name="Labels", overlay=True, max_zoom=19).add_to(fmap)
Fullscreen().add_to(fmap)
LocateControl().add_to(fmap)
folium.Marker(ORIGIN, tooltip="72nd and Dodge", icon=folium.Icon(color="black", icon="home")).add_to(fmap)
order = {"unknown": 0, "no": 1, "maybe": 2, "seated": 3}
for v in sorted(on_map, key=lambda v: order[v["_fit"]]):
    pr = v["_price"]
    size = f"Seats {v['seated']:,}" if v.get("seated") is not None else (f"Up to {other_max(v):,} listed" if other_max(v) else "Size not listed")
    links = []
    if str(v.get("website", "")).startswith("http"):
        links.append(f'<a href="{html.escape(v["website"])}" target="_blank">Website</a>')
    sat = satellite_url(v)
    if sat:
        links.append(f'<a href="{html.escape(sat)}" target="_blank">Google satellite</a>')
    popup = (f"<b>{html.escape(v['name'])}</b><br>{html.escape(v['town'])}, {v['state']}"
             + (f", {round(v['drive_median'])} min" if v.get("drive_median") is not None else "")
             + f"<br>{html.escape(size)}"
             + (f"<br>{money(pr['total'])} for {guests:,}{'' if pr['basis'] == 'food' else ', rental only'}" if pr else "")
             + (f"<br>{' &middot; '.join(links)}" if links else "")
             + ("<br><i>Placed at the town center</i>" if v.get("geo_basis") == "town" else ""))
    folium.CircleMarker((v["lat"], v["lon"]), radius=7 if v["_fit"] == "seated" else 6, color="#222", weight=1,
                        fill=True, fill_color=COLORS[v["_fit"]], fill_opacity=0.95,
                        tooltip=html.escape(v["name"]), popup=folium.Popup(popup, max_width=280)).add_to(fmap)

st.caption(" · ".join(f"{FIT_LABEL[k]}: {counts[k]}" for k in COLORS)
           + ". Click a dot for its card; zoom in to see the grounds. Places without a street address sit at their town's center.")
clicked = st_folium(fmap, height=620, use_container_width=True, returned_objects=["last_object_clicked"])

# The place last clicked on the map, matched by its position.
pick = None
hit = (clicked or {}).get("last_object_clicked")
if hit:
    pick = min(on_map, key=lambda v: (v["lat"] - hit["lat"]) ** 2 + (v["lon"] - hit["lng"]) ** 2, default=None)

if pick:
    st.subheader(pick["name"])
    st.write(f"{TYPES.get(pick['type'], 'Place')} in {pick['town']}, {pick['state']}. {pick.get('address') or ''}")
    pr = pick["_price"]
    a, b, c, d = st.columns(4)
    a.metric("Dinner seats", f"{pick['seated']:,}" if pick.get("seated") is not None else "Not listed")
    b.metric("Largest listed", f"{max(pick.get('seated') or 0, other_max(pick) or 0):,}" if (pick.get("seated") or other_max(pick)) else "Not listed")
    c.metric(f"Price for {guests:,}", money(pr["total"]) + ("" if not pr or pr["basis"] == "food" else " + food") if pr else "Not listed")
    d.metric("Drive", f"{round(pick['drive_median'])} min" if pick.get("drive_median") is not None else "Unknown")
    st.write(f"Catering: {CATER.get(pick.get('catering'), 'Not listed')}")
    for label, url in (("Website", pick.get("website")), ("Google satellite", satellite_url(pick))):
        if url and str(url).startswith("http"):
            st.link_button(label, url)
    with st.expander("Rooms and sizes"):
        for s in pick.get("spaces") or []:
            st.write(f"{s.get('name')}: " + ", ".join(f"{s[k]:,} {k}" for k in ("seated", "standing", "ceremony", "unlabeled") if s.get(k) is not None))
            if s.get("quote"):
                st.caption(f"“{s['quote']}” {s.get('url') or ''}")
    with st.expander("Prices listed"):
        for p in pick.get("prices") or []:
            st.write(f"{str(p.get('item', '')).replace('_', ' ')}: {money(p.get('low'))}"
                     + (f" to {money(p['high'])}" if p.get("high") not in (None, p.get("low")) else "")
                     + (" a guest" if p.get("unit") == "per_person" else "") + (f" ({p['when']})" if p.get("when") else ""))
            if p.get("quote"):
                st.caption(f"“{p['quote']}” {p.get('url') or ''}")

st.subheader("Every place shown")
table = pd.DataFrame([{
    "Place": v["name"], "Town": v["town"], "Kind": TYPES.get(v["type"], v["type"]),
    "Seats": v.get("seated"), "Largest listed": max(v.get("seated") or 0, other_max(v) or 0) or None,
    f"Price for {guests:,}": round(v["_price"]["total"]) if v["_price"] else None,
    "Drive (min)": round(v["drive_median"]) if v.get("drive_median") is not None else None,
    "Fits": FIT_LABEL[v["_fit"]], "Website": v.get("website") if str(v.get("website", "")).startswith("http") else None,
    "Satellite": satellite_url(v),
} for v in pool])
st.dataframe(table, hide_index=True, width="stretch",
             column_config={"Website": st.column_config.LinkColumn(display_text="Open"),
                            "Satellite": st.column_config.LinkColumn(display_text="View"),
                            f"Price for {guests:,}": st.column_config.NumberColumn(format="$%d")})
st.caption("Capacities and prices are as each place lists them, never estimated. Prices are listed prices, not quotes. "
           "Satellite imagery: Esri World Imagery.")
