# AapdaRadar: Live Disaster and Earthquake Radar

**Live earthquakes, cyclones, floods, heat, air and rivers, from all of India down to your village, explained in plain words with what to do.**
A product of [Ibtidaa Tech](https://ibtidaatech.com) · *From Beginning to Impact*

**Live app:** https://aapdaradar.streamlit.app

*AapdaRadar* (आपदा रडार / آپدا ریڈار) means "disaster radar". It works in **English, Hindi and Urdu**, needs no account,
and always keeps a red **112** button pinned to the top. Sign-in with Google is optional and only adds saving and sharing.

> AapdaRadar replaces the author's earlier Colab notebook
> [geo-ai-disaster-pipeline](https://github.com/khurramrashidd/geo-ai-disaster-pipeline) (USGS quakes for 30 days, K-means,
> Isolation Forest and a Folium map). Every idea from the notebook is here, rebuilt as a live public app with many more
> hazards, India from country level to village level, better machine learning, safety help and an MCP server.

![Home](docs/screenshots/home.jpg)

> **Not an official warning service.** AapdaRadar shows public data and estimates. Always follow NDMA, IMD, NCS, INCOIS,
> CWC and your district administration. Nobody, including this app, can predict a particular earthquake.

---

## Features

**Live now**
- **Home and Today's digest:** quakes in India in the last 24 hours, India and neighbours this week, world M5+, red and orange
  alerts, NDMA SACHET alerts, and a one-page daily digest you can read aloud or share.
- **Live earthquakes:** USGS, EMSC and India's National Center for Seismology (NCS) merged without duplicates (same quake = within
  60 s, 60 km and 0.7 magnitude), with filters for region, days, magnitude and source; energy in kilotons of TNT; a depth-coloured map.
  - **Hot zones (DBSCAN)** on the real globe (haversine distance), replacing the notebook's K-means.
  - **Unusual quakes (Isolation Forest)** on magnitude, depth and remoteness, each with a plain reason ("much deeper than usual
    here") found by testing which feature made it stand out.
  - **Explain and share:** an AI (or built-in) explanation of any quake, how strongly it was felt at your place, and a shareable
    alert card (PNG/PDF).
- **Disaster alerts:** GDACS (cyclones, floods, droughts, volcanoes, wildfires, quakes; green/orange/red), NASA EONET (wildfires,
  storms, volcanoes, floods) and **NDMA SACHET** official CAP alerts for Indian states, each with a "what to do" guide.
- **India: state to village:** start with all of India (a map coloured by quakes per state), then pick a state, a district (726) and
  any village or town. Each level shows its quakes, alerts, seismic zone and past disasters; a district or village also gets next
  week's weather, heat, air and river outlook.
- **Near me:** save up to 10 places (home, school, work, family); for each, nearby quakes, alerts, seismic zone and weather risks.
- **Heat, air and rivers:** 7-day forecast with IMD heatwave and cold-wave levels (against the 10-year normal for that place and
  day), IMD heavy-rain levels, wind, CPCB AQI from PM2.5/PM10, and a GEOGLOWS river-flow outlook compared with the same season in
  the last 10 years.
- **Tsunami watch:** large shallow undersea quakes flagged by how likely they could cause a tsunami, with INCOIS links and
  the coastal guide.

**Science and ML**
- **Aftershock forecast:** Reasenberg and Jones (1989) model with generic parameters, updated with the aftershocks seen so far, giving
  the chance of M3+, M5+ and a quake as big as the mainshock in the next day, week and month.
- **Trends and compare:** Gutenberg-Richter b-value (Aki-Utsu maximum likelihood, completeness by maximum curvature) for any region,
  two regions side by side, and a daily history built by the snapshot Action.
- **History explorer:** the USGS catalogue since 1900 around any place (radius and magnitude), with how often big quakes come back.
- **Shaking at my place:** estimated intensity (MMI) from Allen, Wald and Worden (2012), with the felt radius.
- **India seismic zones:** IS 1893 (Part 1): 2016, Zones II to V, for 103 towns (BIS/PIB), and the nearest town zone for any place.

**Stay safe**
- **Safety guides** for earthquake, tsunami, cyclone, flood, landslide, heatwave, cold wave, lightning, wildfire, air pollution and
  drought (before, during, after), and the national and state **helplines** as tap-to-call links.
- **Preparedness kit and family plan:** a 16-item kit checklist and a family plan (meeting places, contacts, medicines, who picks up the
  children) saved in the browser or, if signed in, synced; download it as a PDF.
- **Relief and volunteer help:** official donation routes (PMNRF and state relief funds), volunteering (Aapda Mitra, Red Cross first aid, NSS, NCC, Scouts and Guides) and how to spot relief scams.
- **"I felt it" reports** (sign in): tell others what you felt; a report that matches a real quake shows on the map, others wait for checking.

**Learn**
- **Past disasters in India:** 23 major events from the 1897 Great Assam earthquake to the 2024 Wayanad landslides, by kind and state.
- **Kids and schools:** simple explainers, school drills, a quiz with badges, read aloud.

**More:** Situation report (PDF, CSV, GeoJSON), **Low-data mode** (text only, no map), Impact and SDGs, My account (download or
delete everything), Feedback, About, and an Admin page for moderation.

Every page has large-text options, read-aloud, Urdu right-to-left layout, and works on a phone.

## UN Sustainable Development Goals

| Goal | How AapdaRadar serves it |
|---|---|
| **SDG 11: Sustainable Cities and Communities** (target 11.5, fewer deaths and losses from disasters; 11.b, disaster risk plans) | Village-level risk for every place in India, seismic zones, family plans, school drills and live alerts so people act early. |
| **SDG 13: Climate Action** (target 13.1, resilience to climate hazards; 13.3, awareness) | Heatwave, cold wave, heavy rain, river flood and cyclone outlooks, explained in three languages, with what to do. |
| **SDG 3: Good Health and Well-being** (target 3.9, illness from air pollution; 3.d, early warning) | CPCB air-quality levels, heat-stress advice, first aid in guides, and Tele-MANAS 14416 for anyone in distress. |
| Also helps | SDG 4 (kids and schools), SDG 17 (open data, an MCP server for AI apps). |

## Data sources

All keyless and free. Every page shows which source answered and how old the data is.

| Source | Used for | Licence or terms |
|---|---|---|
| USGS Earthquake Hazards Program (FDSN event API and GeoJSON feeds) | World and South Asia earthquakes, history | Public domain (US Government) |
| EMSC SeismicPortal | Earthquakes (second source) | CC BY 4.0 |
| National Center for Seismology (riseq.seismo.gov.in) | India earthquakes | Public page; read only, no API, may change |
| GDACS | Cyclones, floods, droughts, volcanoes, wildfires | Free use with credit to GDACS (EC JRC / UN OCHA) |
| NASA EONET v3 | Wildfires, storms, volcanoes, floods | Public domain (NASA) |
| NDMA SACHET (CAP RSS) | Official Indian alerts by state | Government of India public feed |
| MET Norway Locationforecast 2.0 | 7-day forecast | CC BY 4.0; commercial use allowed |
| NASA POWER | Past weather for the 10-year normals | Open NASA data |
| NASA GEOS-CF v2 | Air quality forecast (PM2.5, PM10) | Open NASA research data |
| GEOGLOWS ECMWF Streamflow Service v2 | River flow forecast and history | CC BY 4.0 |
| GeoNames (bundled in `data/places_*.json.gz`) | Place search | CC BY 4.0 |
| DataMeet India maps (via udit-001/india-maps-data) | State and district outlines (India's official boundary) | ODbL / CC BY 2.5 IN |
| BIS IS 1893 (Part 1): 2016, PIB release 1496241 | Seismic zones of 103 towns | Government of India |
| OpenStreetMap | Map tiles; Nominatim search for small places ([usage policy](https://operations.osmfoundation.org/policies/nominatim/): one request a second for the whole app, cached, no auto-complete; `NOMINATIM_OFF=1` switches it off) | ODbL |

**About the NCS page:** NCS publishes no public API, so AapdaRadar reads its public table. If NCS changes the page, the app keeps
working with USGS and EMSC and shows NCS as unavailable.

**About seismic zones:** the BIS revision of 2025 (with a new Zone VI for the Himalaya) was withdrawn by BIS on 3 March 2026, so
the zones shown are those of IS 1893 (Part 1): 2016. The zone for a place is the zone of the nearest listed town, marked "approximate"
when that town is far away.

## The science, in short

| What | Method |
|---|---|
| Energy | log10 E (joules) = 1.5 M + 4.8 |
| Felt intensity | Allen, Wald and Worden (2012) intensity prediction equation (hypocentral distance) |
| Hot zones | DBSCAN with haversine distance on latitude and longitude |
| Unusual quakes | Isolation Forest on magnitude, log depth and log remoteness (mean distance to the 5 nearest quakes) |
| b-value | Aki-Utsu maximum likelihood, Mc by maximum curvature + 0.2, Shi and Bolt uncertainty |
| Aftershocks | Reasenberg and Jones (1989): a = -1.67, b = 0.91, p = 1.08, c = 0.05, with a updated from the aftershocks seen (weight n/(n+10)) |
| Aftershock zone | max(20 km, 2 x Wells and Coppersmith rupture length) |
| Heat and cold waves | IMD criteria (departure from normal and absolute thresholds for plains, coast and hills) |
| Rain | IMD: heavy 64.5 mm, very heavy 115.6 mm, extremely heavy 204.5 mm in 24 hours |
| Air | CPCB National AQI sub-indices for PM2.5 and PM10 (24-hour averages) |
| Rivers | GEOGLOWS discharge compared with the same season's percentiles over the past 10 years |

## Daily snapshot (GitHub Action)

`.github/workflows/snapshot.yml` runs every day at 06:47 IST. It saves the live lists to `data/snapshot/latest.json.gz` and adds a
row to `data/snapshot/daily.csv`. If every live source is down, the app shows this saved copy, clearly labelled. Until the first run,
the app falls back to a **made-up sample** labelled in red on every page.

The Action commits once a day, which also makes Streamlit Cloud redeploy once a day; this is expected and harmless. The commit message
carries `[skip ci]`.

## MCP server

AapdaRadar has a Model Context Protocol server with 12 tools, so AI assistants (Claude Desktop, Claude Code, VS Code, Cursor) can ask
for live hazard data: `latest_quakes`, `quakes_near`, `seismic_zone`, `aftershock_chance`, `unusual_quakes`, `hot_zones`,
`disaster_alerts`, `place_risks`, `region_trends`, `safety_guide`, `helplines`, `past_disasters`; plus the resource
`aapdaradar://about` and two prompts.

```
python mcp_server.py            # stdio
python mcp_server.py --http     # Streamable HTTP on http://127.0.0.1:8000/mcp
```

VS Code picks it up from `.vscode/mcp.json`. For Claude Desktop add to `claude_desktop_config.json`:

```json
{"mcpServers": {"aapdaradar": {"command": "C:\\path\\to\\AapdaRadar\\.venv\\Scripts\\python.exe",
                                "args": ["C:\\path\\to\\AapdaRadar\\mcp_server.py"]}}}
```

## Safety and privacy

- **Official sources first:** every alert links to its source; the footer says AapdaRadar is not an official warning service.
- **No predictions:** questions asking when a quake will strike get a clear "nobody can predict earthquakes" answer and the
  aftershock probabilities instead.
- **People first:** if anything written suggests a person may hurt themselves, AapdaRadar shows Tele-MANAS 14416 and 112 instead of
  an AI answer. Emergency words ("trapped", "building collapsed") show 112 at the top.
- **Fully public:** reading needs no account. Saved places and the family plan stay in your browser unless you sign in.
- **Signed-in data:** members are stored under a scrambled code, not their email. "I felt it" places are rounded to about 1 km.
  Reports flagged by three people are hidden until checked. Phone numbers and links are blocked in reports.
- **Your data:** download or delete everything from My account.

## Free services

| Service | Used for | Key |
|---|---|---|
| Pollinations | AI explanations (first try) | none |
| Cloudflare Workers AI, Groq, Google Gemini, OpenRouter (`openrouter/free`) | AI explanations (fallbacks, in this order) | optional, free tiers |
| Built-in explanations | Every explanation still works when all AI is down | none |
| Firebase Firestore (shared `ibtidaasdg` project) | Members, places, plans, reports | service account |
| Google sign-in (Streamlit `st.login`) | Optional accounts | OAuth client |
| GitHub Actions | Daily snapshot | free on public repos |
| Streamlit Community Cloud | Hosting | none |

## Project structure

```
app.py                  Streamlit entry: navigation, sidebar, header, footer
mcp_server.py           MCP server launcher
aapdaradar/
  __init__.py           name, version, links, brand
  config.py             settings from environment or Streamlit secrets
  sources.py            USGS, EMSC, NCS, GDACS, EONET, SACHET, weather and place clients (cached, with stale fallback)
  snapshot.py           saved snapshot and daily history
  seismo.py             energy, intensity, DBSCAN hot zones, Isolation Forest, b-value, aftershocks, tsunami flag
  hazards.py            heat, cold, rain, wind, AQI and river levels
  geo.py                India states, districts and seismic zones (shapely)
  content.py            guides, helplines, past disasters, kids, quiz, kit, relief (data/*.json)
  services.py           profiles, places, plans, felt reports, badges, feedback, moderation, deletion
  ai.py, llm.py         explanations and questions (free AI chain + built-in answers, crisis checks)
  placeview.py          the risk view for one place
  store.py              Firestore (apps/aapdaradar/...) or in-memory store
  ui.py, branding.py    Streamlit glue and Ibtidaa Tech look
  i18n.py               interface text in English, Hindi and Urdu
  components.py         read aloud, speech and the in-browser store (Streamlit components v2)
  pdf.py                situation reports, family plans and alert cards (Noto fonts, HarfBuzz shaping)
  guard.py              per-visitor limits and daily caps
  mcp_server.py         the 12 MCP tools
views/                  one file per page (24)
data/                   India maps, seismic zones, guides, learning content, snapshot
scripts/snapshot.py     daily snapshot (run by the Action, or by hand)
scripts/firebase_setup.py   writes the Streamlit secrets for the shared Firebase project
tests/                  pytest: parsers, science, rules, AI fallbacks, MCP, stores, every page in 3 languages
```

## Run locally (Windows CMD)

```
cd AapdaRadar
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
python scripts\snapshot.py
streamlit run app.py
```

Open http://localhost:8501. `scripts\snapshot.py` fetches today's live data once so the fallback is real, not the sample (optional).
Without secrets it runs with the free AI, an in-memory store and sign-in off. To test sign-in without Google on your own computer:
`set AAPDARADAR_DEV_LOGIN=1` before `streamlit run app.py` (never set it on Streamlit Cloud).
Tests: `pytest -q`, lint: `ruff check .`

## Deploy (new repo + Streamlit Community Cloud)

1. Create the GitHub repo **AapdaRadar** and push this folder.
2. **Allow the Action to commit:** repo → Settings → Actions → General → Workflow permissions → **Read and write** → Save.
   Then Actions → Daily data snapshot → **Run workflow** once.
3. **Google sign-in client:** Google Cloud Console → project **ibtidaasdg** → APIs & Services → Credentials → open the same Web OAuth
   client used for your other SDG apps. Add `https://aapdaradar.streamlit.app/oauth2callback` under **Authorised redirect URIs**. Save.
4. `python scripts\firebase_setup.py --client-id <ID> --client-secret <SECRET>` writes `.streamlit/secrets.toml` (local) and
   `firebase-setup/streamlit_cloud_secrets.toml` (cloud). AapdaRadar writes only under `apps/aapdaradar/...`.
5. share.streamlit.io → **Create app** → repo `khurramrashidd/AapdaRadar`, branch `main`, file `app.py`, URL `aapdaradar`,
   Python 3.12 → **Advanced settings → Secrets**: paste `firebase-setup/streamlit_cloud_secrets.toml` → Deploy.

## Settings (secrets or environment)

| Name | Default | Meaning |
|---|---|---|
| `AAPDARADAR_ADMIN_EMAILS` | khurramrashid0786@gmail.com | comma-separated admin Google accounts |
| `[auth]` | none | Google sign-in for `st.login` (redirect_uri, cookie_secret, client_id, client_secret, server_metadata_url) |
| `[firebase]` or `FIREBASE_SERVICE_ACCOUNT` | none | service account for Firestore; without it data is kept in memory |
| `GROQ_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `CLOUDFLARE_ACCOUNT_ID` + `CLOUDFLARE_API_TOKEN`, `POLLINATIONS_API_KEY` | none | optional free AI keys |
| `AAPDARADAR_AI_PER_HOUR` / `AAPDARADAR_AI_PER_HOUR_SIGNED_IN` | 20 / 60 | AI explanations per visitor per hour |
| `AAPDARADAR_POSTS_PER_HOUR` | 10 | "I felt it" reports and feedback per hour |
| `AAPDARADAR_DATA_PER_HOUR` | 120 | live lookups that miss the cache (place search, history) |
| `AAPDARADAR_CLOUD_TEXT_PER_DAY` | 600 | daily cap on keyed AI calls for the whole app |
| `AAPDARADAR_AI_OFFLINE` / `AAPDARADAR_NET_OFFLINE` | 0 | 1 = built-in answers only / saved data only (tests) |
| `AAPDARADAR_DEV_LOGIN` | 0 | 1 = local test sign-in (your computer only) |

## Screenshots

| Live earthquakes | India: state to village | Aftershock forecast | Phone |
|---|---|---|---|
| ![](docs/screenshots/quakes.jpg) | ![](docs/screenshots/india.jpg) | ![](docs/screenshots/aftershocks.jpg) | ![](docs/screenshots/mobile-home.jpg) |

## Credits

Built by [Khurram Rashid](https://www.linkedin.com/in/khurramrashidd) for Ibtidaa Tech. Earthquake data: USGS, EMSC (CC BY 4.0) and
NCS (Ministry of Earth Sciences). Alerts: GDACS, NASA EONET, NDMA SACHET. Weather: MET Norway (CC BY 4.0) and
NASA POWER. Air: NASA GEOS-CF. Rivers: GEOGLOWS ECMWF Streamflow Service (CC BY 4.0). Places: GeoNames (CC BY 4.0). Maps: DataMeet, OpenStreetMap contributors. Fonts: Noto (SIL Open Font License).

© 2026 Ibtidaa Tech · [ibtidaatech.com](https://ibtidaatech.com) · ibtidaatech@gmail.com

## Licence

© 2026 Ibtidaa Tech. All rights reserved. The code is here to read. To use, copy or change it, ask ibtidaatech@gmail.com
first. Parts made by others keep their own licences. See [LICENSE](LICENSE).
