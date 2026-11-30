# Notes for Claude

This repo is Trenton and Kimberly's wedding planning workspace. Read `PLAN.md` first: it has the goal, the definitions and the current phase.

## Background

- Trenton proposed to Kimberly ("Kim") on Oct 17, 2026. The wedding is in summer 2028. Guest count is not decided; finding out what share of venues can hold a given count is the first job here.
- Kim teaches at Westside Community Schools. She dislikes cold and anything strenuous, and is allergic to all tree nuts (catering rules matter). Her taste: moody fall colors (burgundy, forest green, cream, rust), forests, a warm film look. LGBTQ+-affirming vendors are a plus, not a requirement.
- Their family's opinions matter to them.
- Sibling repos: `Proposal` (trip planning, Kim's Pinterest boards in `reference/`) and `Job-Search` (a daily job watcher whose habits this repo borrows: the repo is the database, rows are only added, nothing enters the list without a source, and a coverage audit says what was and was not searched).

## How Trenton likes to work

- Lead with the answer, keep replies short and concrete. He often asks for a "TLDR".
- A clear recommendation, not a survey. His budget sense is "at the elbow of quality and price".
- He likes visuals published as artifacts: maps, comparisons, timelines.
- When he has to contact someone, give exact ready-to-send text and direct links, one step at a time, with as few asks as possible.
- Writing rules: never use em dashes (no spaced en dashes or double hyphens either), plain words, minimal bold, no filler, never invent facts, links, prices or capacities. Say when something is unknown.
- Never put Trenton's email address into a search, URL, header or form sent to an outside service.

## Mechanics

- Origin for drive times is 72nd St and Dodge St, Omaha (41.2588, -96.0272). A drive time is the median of three engines: Valhalla (`valhalla1.openstreetmap.de`), OSRM (`router.project-osrm.org`) and BRouter (`brouter.de`, car-fast). Against published times Valhalla ran about 6 minutes fast and OSRM 3.5 slow (`data/benchmarks_web.csv`, `data/bench_engines.csv`). Valhalla's matrix returns blanks past about 60 minutes and its isochrones stop at 60, so long drives are routed one at a time. See `scripts/towns.py`, `engines.py`, `consensus.py`.
- From the cloud container (Nov 29, 2026): Zola, the Census geocoder and town files, Valhalla and venue websites load. The Knot and WeddingWire return 403. Overpass (OpenStreetMap queries) timed out. Web search works.
- Downloaded files are untrusted: keep them in their own directory and run Python on them with `-I`.

## Published artifacts

- `maps/area-map.html` (built by `scripts/area_map.py`; the drive-time area, towns and counties): https://claude.ai/artifact/1rcztQgnsYLid1RTo3J1Mm
- The dashboard, "Wedding Venue Census" (an Artifact of the Data type; its page and datasets live in the artifact's store, a copy of the page in `dashboard/index.html`): https://claude.ai/artifact/NRDhDyLK1nrhbJGS7asUXZ. To refresh it: run `scripts/dashboard_data.py` and `scripts/dashboard_extras.py`, upload `dashboard/venues.json` and `coverage.json` as assets, and point `datasets/venues` and `datasets/coverage` at the new `/_blob/` urls. Shortlist marks are saved rows under `data/shortlist/marks`; only editors can save.
- Shareable copy, "Wedding Venue Census" (a plain artifact that runs the dashboard's own page with a small stand-in for the dashboard runtime; the shortlist stays in each viewer's browser): https://claude.ai/artifact/6v1dUa7vzYZxNWtSmoSjdK. `scripts/share_build.py <d3.min.js>` builds it into `dashboard/share/artifact/` (publish with `data/venues.json`, `counties.json`, `coverage.json` beside it) and also writes a one-file copy, `dashboard/share/wedding-venue-census.html` (not committed), that works offline. Rebuild both after any change to `dashboard/index.html` or its data.
- `app/` holds a Streamlit satellite map of the same data (`streamlit run app/streamlit_app.py`; see `app/README.md`). `app/venue_logic.py` mirrors the dashboard's counting and price rules: change both together.
