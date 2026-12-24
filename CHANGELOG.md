# Changelog

## 1.0.0 (22 December 2026)

First release of AapdaRadar, the live public app that replaces the geo-ai-disaster-pipeline Colab notebook.

- Live earthquakes from USGS, EMSC and NCS, merged without duplicates, with energy, depth map and filters.
- DBSCAN hot zones (haversine) in place of K-means; Isolation Forest unusual quakes with plain reasons.
- Disaster alerts from GDACS, NASA EONET and NDMA SACHET, with what-to-do guides.
- India from country to state, district (726) and village, with seismic zones (IS 1893: 2016) and past disasters.
- Near me with up to 10 saved places; heat, cold, rain, wind, AQI and river-flow outlooks for any place.
- Tsunami watch, aftershock forecast (Reasenberg and Jones), b-value trends and region comparison, history since 1900,
  shaking at my place (Allen, Wald and Worden 2012).
- Safety guides for 11 hazards, helplines, preparedness kit, family plan (PDF), relief and volunteer help, relief scam tips.
- Optional Google sign-in: synced places and family plan, "I felt it" reports, quiz badges, admin moderation.
- Kids and schools corner, today's digest, situation report (PDF, CSV, GeoJSON), shareable alert cards, low-data mode.
- English, Hindi and Urdu; read aloud; large text; Ibtidaa Tech look.
- Free AI explanations with built-in fallbacks; MCP server with 12 tools; daily snapshot GitHub Action.

### Licence update, December 2026

- Forecast (MET Norway), normals (NASA POWER), air (NASA GEOS-CF), rivers (GEOGLOWS) and places (GeoNames) replace Open-Meteo's free API, which is for non-commercial use only.
- PDF cards use PDFium (Apache/BSD) instead of PyMuPDF (AGPL).
