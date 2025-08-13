# HomeFindr — Rental Search (Flask)

A modern, responsive rental search web app with filters, map, gallery, contact form, and infinite scroll.

## Features
- Filters: location, price range, bedrooms, property type
- Interactive map (Leaflet + OpenStreetMap)
- Responsive grid of listings with cards
- Listing detail page with gallery and contact form
- Infinite scroll (IntersectionObserver) with backend pagination
- JSON API: `/api/properties` and `/api/properties/<id>`
- SQLite + SQLAlchemy for easy data updates
- Seed script baked into app — first run auto-generates sample data

## Quickstart
```bash
cd rental_search
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
python app.py
# Open http://127.0.0.1:5000
```

## Update data
- Modify `seed_sample_data()` in `app.py` to change defaults, or
- Use Python shell to insert/update rows in the `Property` and `PropertyImage` tables.

## API
- GET `/api/properties?location=&min_price=&max_price=&bedrooms=&property_type=&page=&per_page=`
- GET `/api/properties/<id>`
- POST `/api/inquiry` (JSON: property_id, name, email, phone, message)
