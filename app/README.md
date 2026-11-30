# Satellite map app

A Streamlit app that shows every venue in the census on satellite imagery, with the dashboard's filters: guest count, wedding venues or everything, drive time, kind of place and catering. Click a dot for its card, then zoom in to see the building, parking and grounds. It reads `dashboard/venues.json`, the same file the dashboard uses, and counts and prices places the same way (`venue_logic.py` mirrors the dashboard's code).

## Run it on your computer

From the repo root, with Python 3.10 or later:

```
pip install -r app/requirements.txt
streamlit run app/streamlit_app.py
```

It opens in your browser at http://localhost:8501.

## Put it online

Streamlit Community Cloud runs apps from a GitHub repository for free. Sign in at https://share.streamlit.io with GitHub, choose New app, pick this repository and branch, and set the main file path to `app/streamlit_app.py`. Because the repository is private, check the app's sharing settings so only the people you invite can open it.

## Map sources

Satellite imagery is Esri World Imagery, with Esri's town and road labels on top; the street map is OpenStreetMap. Both are free map tiles loaded by your browser, credited at the bottom of the map. Each place also has a "Google satellite" link that opens Google Maps' satellite view at its address, for places whose street address was located.
