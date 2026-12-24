"""Live public data, free and keyless, each with a cache and a fallback:

- Earthquakes: USGS (FDSN event service and real-time feeds), EMSC SeismicPortal, India's National Center for
  Seismology (its public "recent earthquakes" page; there is no official API, so it may break)
- Disaster alerts: GDACS (UN and European Commission: earthquakes, tropical cyclones, floods, volcanoes, droughts,
  wildfires), NASA EONET natural events, and NDMA SACHET (India's official CAP alert feed)
- Forecast: MET Norway. Past weather: NASA POWER. Air quality: NASA GEOS-CF. Rivers: GEOGLOWS. Places: GeoNames, OpenStreetMap

Every record is a plain dict so it can be cached, saved in a snapshot and turned into a table. When a source fails
the last good answer is reused, then the daily snapshot in data/snapshot/ (written by the GitHub Action)."""

from __future__ import annotations

import hashlib
import html
import re
import threading
import time
import xml.etree.ElementTree as ET
from datetime import UTC, date, datetime, timedelta
from html.parser import HTMLParser

import httpx

from . import config, geo, opendata, snapshot
from .net import USER_AGENT, ServiceError, client

USGS_QUERY = "https://earthquake.usgs.gov/fdsnws/event/1/query"
USGS_FEED = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/{level}_{window}.geojson"
EMSC_QUERY = "https://www.seismicportal.eu/fdsnws/event/1/query"
NCS_PAGE = "https://riseq.seismo.gov.in/riseq/earthquake"
GDACS_SEARCH = "https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH"
EONET_EVENTS = "https://eonet.gsfc.nasa.gov/api/v3/events"
SACHET_RSS = "https://sachet.ndma.gov.in/cap_public_website/rss/rss_india.xml"
SACHET_BASE = "https://sachet.ndma.gov.in/cap_public_website/"
GEOCODE = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST = "https://api.open-meteo.com/v1/forecast"
ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
AIR = "https://air-quality-api.open-meteo.com/v1/air-quality"
FLOOD = "https://flood-api.open-meteo.com/v1/flood"

DATA_TIMEOUT = httpx.Timeout(25.0, connect=10.0)
SOURCE_NAMES = {"usgs": "USGS", "emsc": "EMSC", "ncs": "NCS India", "gdacs": "GDACS", "eonet": "NASA EONET",
                "sachet": "NDMA SACHET", "metno": "MET Norway", "nasa-power": "NASA POWER", "geos-cf": "NASA GEOS-CF",
                "geoglows": "GEOGLOWS", "geonames": "GeoNames", "snapshot": "Saved snapshot", "sample": "Sample data"}


class Fetch(dict):
    """A list of records plus where they came from: {"items", "source", "ok", "error", "fetched", "stale"}."""

    @property
    def items(self) -> list[dict]:
        return self["items"]


def _fetch(items, source, ok=True, error="", stale=False, fetched=None) -> Fetch:
    return Fetch(items=items, source=source, ok=ok, error=error, stale=stale,
                 fetched=fetched or datetime.now(UTC).replace(microsecond=0).isoformat())


# ------------------------------------------------------------------ cache
_cache: dict[str, tuple[float, object]] = {}
_lock = threading.Lock()
_health: dict[str, dict] = {}


def health() -> dict[str, dict]:
    """Last result of every source: ok, error, when. Shown on the admin page."""
    with _lock:
        return {k: dict(v) for k, v in _health.items()}


def _note(source: str, ok: bool, error: str = "") -> None:
    with _lock:
        h = _health.setdefault(source, {"ok": 0, "fail": 0})
        h["ok" if ok else "fail"] += 1
        h["last_ok"] = ok
        h["last_error"] = error[:200]
        h["when"] = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")


def cached(key: str, ttl: float, fn, source: str):
    """fn() through a TTL cache. On failure the last good value is returned (marked stale); with none, the error is raised."""
    now = time.monotonic()
    with _lock:
        hit = _cache.get(key)
    if hit and now - hit[0] < ttl:
        return hit[1]
    try:
        value = fn()
        _note(source, True)
    except Exception as exc:  # noqa: BLE001 - any source failure falls back
        _note(source, False, f"{type(exc).__name__}: {exc}")
        if hit:
            old = hit[1]
            if isinstance(old, Fetch):
                return Fetch({**old, "stale": True, "error": str(exc)[:200]})
            return old
        raise
    with _lock:
        _cache[key] = (now, value)
    return value


def clear_cache() -> None:
    with _lock:
        _cache.clear()


def _get(url: str, params: dict | None = None, transport=None) -> httpx.Response:
    if config.net_offline():
        raise ServiceError("live data switched off (offline mode)")
    with client(transport, DATA_TIMEOUT) as c:
        r = c.get(url, params=params)
    if r.status_code == 204:
        return r
    if r.status_code >= 400:
        raise ServiceError(f"HTTP {r.status_code}", r.status_code)
    return r


def _place_data(url: str, params: dict, transport=None) -> dict:
    """Weather, air, rivers and places, from sources that allow commercial use (see opendata.py)."""
    if config.net_offline():
        raise ServiceError("live data switched off (offline mode)")
    try:
        return opendata.get_json(url, params, agent=USER_AGENT, key=config.open_meteo_key(), transport=transport, nominatim=config.nominatim_on())
    except httpx.HTTPError as exc:
        raise ServiceError(str(exc)) from exc


def _iso(dt: datetime) -> str:
    return dt.astimezone(UTC).replace(microsecond=0).isoformat()


def parse_time(value) -> datetime | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    if isinstance(value, int | float):
        return datetime.fromtimestamp(value / 1000, UTC)
    text = str(value).strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


# ------------------------------------------------------------------ earthquakes
def quake(**kw) -> dict:
    """One earthquake record with every field present."""
    base = {"id": "", "time": "", "lat": 0.0, "lon": 0.0, "depth": 0.0, "mag": 0.0, "mag_type": "", "place": "",
            "source": "", "sources": [], "url": "", "felt": None, "cdi": None, "mmi": None, "alert": None,
            "tsunami": 0, "sig": None, "status": ""}
    base.update(kw)
    base["sources"] = base["sources"] or [base["source"]]
    return base


def usgs_parse(data: dict) -> list[dict]:
    out = []
    for f in data.get("features", []):
        p, c = f.get("properties") or {}, (f.get("geometry") or {}).get("coordinates") or [None, None, None]
        if p.get("mag") is None or c[0] is None or p.get("type", "earthquake") != "earthquake":
            continue
        t = parse_time(p.get("time"))
        out.append(quake(id="us:" + str(f.get("id")), time=_iso(t), lat=float(c[1]), lon=float(c[0]),
                         depth=float(c[2] or 0), mag=float(p["mag"]), mag_type=p.get("magType") or "", place=p.get("place") or "",
                         source="usgs", url=p.get("url") or "", felt=p.get("felt"), cdi=p.get("cdi"), mmi=p.get("mmi"),
                         alert=p.get("alert"), tsunami=int(p.get("tsunami") or 0), sig=p.get("sig"), status=p.get("status") or ""))
    return out


def usgs_feed(level: str = "4.5", window: str = "month", transport=None) -> Fetch:
    """USGS real-time feed: level in significant, 4.5, 2.5, 1.0, all; window in hour, day, week, month."""
    def run():
        r = _get(USGS_FEED.format(level=level, window=window), transport=transport)
        return _fetch(usgs_parse(r.json()), "usgs")
    return cached(f"usgs_feed:{level}:{window}", 300, run, "usgs")


def usgs_query(start: date | datetime, end: date | datetime | None = None, minmag: float = 2.5,
               bbox: tuple[float, float, float, float] | None = None, center: tuple[float, float, float] | None = None,
               limit: int = 20000, orderby: str = "time", transport=None, ttl: float = 900) -> Fetch:
    """USGS FDSN event query. bbox = (lon_min, lat_min, lon_max, lat_max); center = (lat, lon, radius_km)."""
    params = {"format": "geojson", "starttime": str(start)[:19], "minmagnitude": minmag, "limit": limit, "orderby": orderby,
              "eventtype": "earthquake"}
    if end:
        params["endtime"] = str(end)[:19]
    if bbox:
        params.update(minlongitude=bbox[0], minlatitude=bbox[1], maxlongitude=bbox[2], maxlatitude=bbox[3])
    if center:
        params.update(latitude=round(center[0], 3), longitude=round(center[1], 3), maxradiuskm=min(20001.6, center[2]))

    def run():
        r = _get(USGS_QUERY, params, transport)
        return _fetch(usgs_parse(r.json()) if r.status_code != 204 else [], "usgs")
    key = "usgs_q:" + "&".join(f"{k}={v}" for k, v in sorted(params.items()))
    return cached(key, ttl, run, "usgs")


def emsc_parse(data: dict) -> list[dict]:
    out = []
    for f in data.get("features", []):
        p = f.get("properties") or {}
        if p.get("mag") is None or p.get("lat") is None:
            continue
        if (p.get("evtype") or "ke") not in ("ke", "se", ""):  # known/suspected earthquake only
            continue
        t = parse_time(p.get("time"))
        uid = p.get("unid") or f.get("id") or p.get("source_id")
        out.append(quake(id="em:" + str(uid), time=_iso(t), lat=float(p["lat"]), lon=float(p["lon"]),
                         depth=float(p.get("depth") or 0), mag=float(p["mag"]), mag_type=p.get("magtype") or "",
                         place=(p.get("flynn_region") or "").title(), source="emsc",
                         url=f"https://www.seismicportal.eu/eventdetails.html?unid={uid}", status=p.get("auth") or ""))
    return out


def emsc_query(start: date | datetime, end: date | datetime | None = None, minmag: float = 2.5,
               bbox: tuple[float, float, float, float] | None = None, limit: int = 2000, transport=None) -> Fetch:
    params = {"format": "json", "start": str(start)[:19], "minmag": minmag, "limit": limit, "orderby": "time"}
    if end:
        params["end"] = str(end)[:19]
    if bbox:
        params.update(minlon=bbox[0], minlat=bbox[1], maxlon=bbox[2], maxlat=bbox[3])

    def run():
        r = _get(EMSC_QUERY, params, transport)
        return _fetch(emsc_parse(r.json()) if r.status_code != 204 else [], "emsc")
    return cached("emsc:" + "&".join(f"{k}={v}" for k, v in sorted(params.items())), 600, run, "emsc")


class _Rows(HTMLParser):
    """Collects the text of every table cell, row by row."""

    def __init__(self):
        super().__init__()
        self.rows: list[list[str]] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._row is not None and self._cell is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self._row:
                self.rows.append(self._row)
            self._row = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


IST = timedelta(hours=5, minutes=30)
_NUM = re.compile(r"-?\d+(?:\.\d+)?")


def ncs_parse(page: str) -> list[dict]:
    """Rows of NCS's recent earthquake table: magnitude, origin time (IST), lat, long, depth, region, location, status.
    The column order is found from the header row when there is one; rows that do not parse are skipped."""
    p = _Rows()
    p.feed(page)
    out, cols = [], None
    for row in p.rows:
        low = [c.lower() for c in row]
        if any("magnitude" in c for c in low) and any("lat" in c for c in low):
            cols = {name: next((i for i, c in enumerate(low) if key in c), None)
                    for name, key in (("mag", "magnitude"), ("time", "origin"), ("lat", "lat"), ("lon", "long"),
                                      ("depth", "depth"), ("region", "region"), ("place", "location"), ("status", "type"))}
            continue
        if len(row) < 6:
            continue
        c = cols or {"mag": 0, "time": 1, "lat": 2, "lon": 3, "depth": 4, "region": 5, "place": 6, "status": 7}
        try:
            cell = lambda k, row=row, c=c: row[c[k]] if c.get(k) is not None and c[k] < len(row) else ""  # noqa: E731
            mag = float(_NUM.search(cell("mag")).group())
            lat = float(_NUM.search(cell("lat")).group())
            lon = float(_NUM.search(cell("lon")).group())
            dep = float(_NUM.search(cell("depth")).group()) if _NUM.search(cell("depth")) else 0.0
            tm = re.search(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(:\d{2})?", cell("time"))
            t = datetime.fromisoformat(tm.group().replace(" ", "T")).replace(tzinfo=UTC) - IST
        except (AttributeError, ValueError, KeyError, IndexError):
            continue
        place = cell("place") or cell("region")
        qid = f"ncs:{t:%Y%m%d%H%M%S}:{lat:.2f}:{lon:.2f}"
        out.append(quake(id=qid, time=_iso(t), lat=lat, lon=lon, depth=dep, mag=mag, mag_type="ML", place=place,
                         source="ncs", url=NCS_PAGE, status=cell("status")))
    return out


def ncs_recent(transport=None) -> Fetch:
    def run():
        r = _get(NCS_PAGE, transport=transport)
        rows = ncs_parse(r.text)
        if not rows:
            raise ServiceError("the NCS page layout has changed (no rows found)")
        return _fetch(rows, "ncs")
    return cached("ncs", 600, run, "ncs")


def same_quake(a: dict, b: dict) -> bool:
    ta, tb = parse_time(a["time"]), parse_time(b["time"])
    return (abs((ta - tb).total_seconds()) <= 60 and geo.km(a["lat"], a["lon"], b["lat"], b["lon"]) <= 60
            and abs(a["mag"] - b["mag"]) <= 0.7)


SOURCE_RANK = {"usgs": 0, "ncs": 1, "emsc": 2, "snapshot": 3, "sample": 4}


def merge_quakes(*lists: list[dict]) -> list[dict]:
    """One list without duplicates (same quake within 60 s, 60 km, 0.7 magnitude). USGS records are kept first (they carry
    felt reports, intensity and alerts), NCS next for India; every source that saw it is listed in `sources`."""
    rows = sorted((q for lst in lists for q in lst), key=lambda q: (q["time"], SOURCE_RANK.get(q["source"], 9)))
    out: list[dict] = []
    for q in rows:
        t = parse_time(q["time"])
        dup = None
        for o in reversed(out[-60:]):
            if (t - parse_time(o["time"])).total_seconds() > 60:
                break
            if same_quake(o, q):
                dup = o
                break
        if dup is None:
            out.append(dict(q, sources=list(q.get("sources") or [q["source"]])))
            continue
        if SOURCE_RANK.get(q["source"], 9) < SOURCE_RANK.get(dup["source"], 9):
            srcs = dup["sources"]
            dup.clear()
            dup.update(q, sources=srcs)
        for s in q.get("sources") or [q["source"]]:
            if s not in dup["sources"]:
                dup["sources"].append(s)
    return sorted(out, key=lambda q: q["time"], reverse=True)


def recent_quakes(days: int = 30, transport=None) -> Fetch:
    """The app's main earthquake list: the world M4.5+ (USGS), South Asia M2.5+ (USGS and EMSC) and India's NCS list,
    for the last `days` days, merged. Falls back to the daily snapshot when every source fails."""
    start = (datetime.now(UTC) - timedelta(days=days)).date()
    parts, used, errors = [], [], []
    calls = [("usgs", lambda: usgs_feed("4.5", "month", transport) if days <= 30 else usgs_query(start, minmag=4.5, transport=transport)),
             ("usgs", lambda: usgs_query(start, minmag=2.5, bbox=geo.SOUTH_ASIA_BBOX, transport=transport)),
             ("emsc", lambda: emsc_query(start, minmag=2.5, bbox=geo.SOUTH_ASIA_BBOX, transport=transport)),
             ("ncs", lambda: ncs_recent(transport))]
    for name, call in calls:
        try:
            f = call()
            parts.append(f.items)
            if name not in used:
                used.append(name)
            if f.get("stale"):
                errors.append(f"{SOURCE_NAMES[name]}: showing the last good copy")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{SOURCE_NAMES[name]}: {str(exc)[:120]}")
    if not parts or not any(parts):
        snap = snapshot.load()
        rows = [q for q in snap.get("quakes", []) if q["time"] >= start.isoformat()] or snap.get("quakes", [])
        return _fetch(rows, snap.get("kind", "snapshot"), ok=False, error="; ".join(errors), stale=True, fetched=snap.get("made"))
    cutoff = start.isoformat()
    rows = [q for q in merge_quakes(*parts) if q["time"] >= cutoff]
    return _fetch(rows, "+".join(used), ok=not errors, error="; ".join(errors))


def history(lat: float, lon: float, radius_km: float, minmag: float = 4.5, since: int = 1900, transport=None) -> Fetch:
    """USGS catalogue since `since` within a radius (for the history explorer and region comparison)."""
    return usgs_query(f"{since}-01-01", minmag=minmag, center=(lat, lon, radius_km), transport=transport, ttl=6 * 3600)


# ------------------------------------------------------------------ disaster alerts
GDACS_KINDS = {"EQ": "earthquake", "TC": "cyclone", "FL": "flood", "VO": "volcano", "DR": "drought", "WF": "wildfire"}
EONET_KINDS = {"severeStorms": "storm", "wildfires": "wildfire", "volcanoes": "volcano", "floods": "flood",
               "landslides": "landslide", "drought": "drought", "dustHaze": "dust", "earthquakes": "earthquake",
               "tempExtremes": "heat", "snow": "snow", "seaLakeIce": "ice", "waterColor": "water", "manmade": "manmade"}


def event(**kw) -> dict:
    base = {"id": "", "kind": "", "title": "", "lat": None, "lon": None, "start": "", "end": "", "level": None, "country": "",
            "severity": "", "url": "", "source": "", "current": True}
    base.update(kw)
    return base


def gdacs_parse(data: dict) -> list[dict]:
    out = []
    for f in data.get("features", []):
        p = f.get("properties") or {}
        g = f.get("geometry") or {}
        if g.get("type") != "Point":
            continue
        lon, lat = g["coordinates"][:2]
        kind = GDACS_KINDS.get(p.get("eventtype"), "other")
        sev = (p.get("severitydata") or {}).get("severitytext") or ""
        out.append(event(id=f"gd:{p.get('eventtype')}:{p.get('eventid')}", kind=kind, title=p.get("name") or p.get("description") or kind,
                         lat=float(lat), lon=float(lon), start=p.get("fromdate") or "", end=p.get("todate") or "",
                         level=(p.get("alertlevel") or "").lower() or None, country=p.get("country") or "", severity=sev,
                         url=(p.get("url") or {}).get("report") or "", source="gdacs",
                         current=str(p.get("iscurrent", "true")).lower() == "true"))
    return out


def gdacs(days: int = 30, transport=None) -> Fetch:
    today = datetime.now(UTC).date()
    params = {"eventlist": "EQ;TC;FL;VO;DR;WF", "fromdate": str(today - timedelta(days=days)), "todate": str(today + timedelta(days=1)),
              "alertlevel": "green;orange;red"}

    def run():
        r = _get(GDACS_SEARCH, params, transport)
        return _fetch(gdacs_parse(r.json()) if r.status_code != 204 and r.text.strip() else [], "gdacs")
    try:
        return cached(f"gdacs:{days}", 900, run, "gdacs")
    except Exception as exc:  # noqa: BLE001
        snap = snapshot.load()
        return _fetch([e for e in snap.get("events", []) if e["source"] == "gdacs"], snap.get("kind", "snapshot"), ok=False,
                      error=str(exc)[:200], stale=True, fetched=snap.get("made"))


def eonet_parse(data: dict) -> list[dict]:
    out = []
    for e in data.get("events", []):
        geoms = [g for g in e.get("geometry") or [] if g.get("type") == "Point"]
        if not geoms:
            continue
        last = geoms[-1]
        lon, lat = last["coordinates"][:2]
        cat = (e.get("categories") or [{}])[0].get("id", "")
        mag = last.get("magnitudeValue")
        sev = f"{mag:g} {last.get('magnitudeUnit') or ''}".strip() if isinstance(mag, int | float) else ""
        src = (e.get("sources") or [{}])[0].get("url") or e.get("link") or ""
        out.append(event(id=f"eo:{e.get('id')}", kind=EONET_KINDS.get(cat, "other"), title=e.get("title") or "",
                         lat=float(lat), lon=float(lon), start=geoms[0].get("date") or "", end=e.get("closed") or last.get("date") or "",
                         severity=sev, url=src, source="eonet", current=not e.get("closed")))
    return out


def eonet(days: int = 30, transport=None) -> Fetch:
    params = {"status": "open", "days": days, "limit": 500}

    def run():
        r = _get(EONET_EVENTS, params, transport)
        return _fetch(eonet_parse(r.json()), "eonet")
    try:
        return cached(f"eonet:{days}", 1800, run, "eonet")
    except Exception as exc:  # noqa: BLE001
        snap = snapshot.load()
        return _fetch([e for e in snap.get("events", []) if e["source"] == "eonet"], snap.get("kind", "snapshot"), ok=False,
                      error=str(exc)[:200], stale=True, fetched=snap.get("made"))


SACHET_LEVEL = [(re.compile(r"\bred\b|extremely|severe|लाल|अति", re.I), "red"),
                (re.compile(r"\borange\b|warning|नारंगी|चेतावनी", re.I), "orange"),
                (re.compile(r"\byellow\b|watch|advisory|alert|पीला|सतर्क", re.I), "yellow")]
SACHET_KIND = [(re.compile(r"cyclon|चक्रवात", re.I), "cyclone"), (re.compile(r"flood|बाढ़|inundat", re.I), "flood"),
               (re.compile(r"heat|लू|गर्म", re.I), "heat"), (re.compile(r"cold|शीत|ठंड", re.I), "cold"),
               (re.compile(r"fog|कोहरा", re.I), "fog"), (re.compile(r"thunder|lightning|बिजली|गरज", re.I), "thunderstorm"),
               (re.compile(r"rain|वर्षा|बारिश", re.I), "rain"), (re.compile(r"tsunami|सुनामी", re.I), "tsunami"),
               (re.compile(r"landslide|भूस्खलन", re.I), "landslide"), (re.compile(r"avalanche|हिमस्खलन", re.I), "avalanche"),
               (re.compile(r"fire|आग|वनाग्नि", re.I), "wildfire"), (re.compile(r"wind|हवा|squall", re.I), "wind"),
               (re.compile(r"earthquake|भूकंप", re.I), "earthquake")]


def sachet_parse(xml_text: str) -> list[dict]:
    root = ET.fromstring(xml_text.encode("utf-8") if isinstance(xml_text, str) else xml_text)
    out = []
    for it in root.iter("item"):
        get = lambda tag, it=it: html.unescape((it.findtext(tag) or "").strip())  # noqa: E731
        title, desc = get("title"), re.sub(r"<[^>]+>", " ", get("description"))
        text = f"{title} {desc}"
        link = get("link")
        if link and not link.startswith("http"):
            link = SACHET_BASE + link.lstrip("/")
        pub = get("pubDate")
        try:
            from email.utils import parsedate_to_datetime

            when = _iso(parsedate_to_datetime(pub)) if pub else ""
        except (TypeError, ValueError):
            when = ""
        level = next((lv for rx, lv in SACHET_LEVEL if rx.search(text)), None)
        kind = next((k for rx, k in SACHET_KIND if rx.search(text)), "other")
        states = [s for s in geo.states() if s.lower() in text.lower()]
        ident = re.search(r"identifier=(\d+)", link)
        out.append(event(id="sa:" + (ident.group(1) if ident else hashlib.sha1(title.encode()).hexdigest()[:12]),
                         kind=kind, title=title, start=when, level=level, country="India", severity=desc[:300], url=link,
                         source="sachet", states=states, author=get("author") or get("category")))
    return out


def sachet(transport=None) -> Fetch:
    def run():
        r = _get(SACHET_RSS, transport=transport)
        return _fetch(sachet_parse(r.text), "sachet")
    try:
        return cached("sachet", 600, run, "sachet")
    except Exception as exc:  # noqa: BLE001
        snap = snapshot.load()
        return _fetch(snap.get("sachet", []), snap.get("kind", "snapshot"), ok=False, error=str(exc)[:200], stale=True,
                      fetched=snap.get("made"))


def all_events(days: int = 30, transport=None) -> Fetch:
    a, b = gdacs(days, transport), eonet(days, transport)
    errs = "; ".join(x for x in (a.get("error"), b.get("error")) if x)
    return _fetch(a.items + b.items, f"{a['source']}+{b['source']}", ok=a["ok"] and b["ok"], error=errs,
                  stale=a.get("stale") or b.get("stale"))


# ------------------------------------------------------------------ places and weather (MET Norway, NASA, GEOGLOWS, GeoNames)
def geocode(name: str, count: int = 10, india_only: bool = False, transport=None) -> list[dict]:
    name = " ".join(name.split())[:80]
    if len(name) < 2:
        return []
    params = {"name": name, "count": count, "language": "en", "format": "json"}
    if india_only:
        params["countryCode"] = "IN"

    def run():
        data = _place_data(GEOCODE, params, transport)
        rows = []
        for x in data.get("results") or []:
            rows.append({"name": x.get("name", ""), "lat": float(x["latitude"]), "lon": float(x["longitude"]),
                         "country": x.get("country_code", ""), "admin1": x.get("admin1", ""), "admin2": x.get("admin2", ""),
                         "admin3": x.get("admin3", ""), "population": x.get("population"), "elevation": x.get("elevation"),
                         "kind": x.get("feature_code", "")})
        return rows
    return cached(f"geo:{name.lower()}:{count}:{india_only}", 86400, run, "geonames")


def forecast(lat: float, lon: float, transport=None) -> dict:
    """7-day daily forecast plus the place's elevation."""
    params = {"latitude": round(lat, 3), "longitude": round(lon, 3), "timezone": "auto", "forecast_days": 7,
              "daily": "temperature_2m_max,temperature_2m_min,apparent_temperature_max,precipitation_sum,"
                       "precipitation_probability_max,wind_gusts_10m_max,weather_code,uv_index_max",
              "current": "temperature_2m,relative_humidity_2m,apparent_temperature,wind_speed_10m,weather_code"}

    def run():
        return _place_data(FORECAST, params, transport)
    return cached(f"fc:{params['latitude']}:{params['longitude']}", 1800, run, "metno")


def normals(lat: float, lon: float, years: int = 10, transport=None) -> dict:
    """Daily max and min temperature for the past `years` years (NASA POWER), for "departure from normal"."""
    end = datetime.now(UTC).date() - timedelta(days=6)
    params = {"latitude": round(lat, 2), "longitude": round(lon, 2), "start_date": str(end - timedelta(days=round(365.25 * years))),
              "end_date": str(end), "daily": "temperature_2m_max,temperature_2m_min", "timezone": "auto"}

    def run():
        return _place_data(ARCHIVE, params, transport)
    return cached(f"norm:{params['latitude']}:{params['longitude']}:{years}", 7 * 86400, run, "nasa-power")


def air(lat: float, lon: float, transport=None) -> dict:
    params = {"latitude": round(lat, 3), "longitude": round(lon, 3), "hourly": "pm2_5,pm10,us_aqi", "past_days": 1,
              "forecast_days": 4, "timezone": "auto"}

    def run():
        return _place_data(AIR, params, transport)
    return cached(f"air:{params['latitude']}:{params['longitude']}", 1800, run, "geos-cf")


def river(lat: float, lon: float, transport=None) -> dict:
    """GEOGLOWS river discharge near a place: a 15-day forecast, plus 10 years of history for "normal"."""
    la, lo = round(lat, 3), round(lon, 3)

    def run():
        now = _place_data(FLOOD, {"latitude": la, "longitude": lo, "daily": "river_discharge", "forecast_days": 15},
                          transport)
        end = datetime.now(UTC).date() - timedelta(days=8)
        past = _place_data(FLOOD, {"latitude": la, "longitude": lo, "daily": "river_discharge", "start_date": str(end - timedelta(days=3652)),
                            "end_date": str(end)}, transport)
        return {"now": now, "past": past}
    return cached(f"river:{la}:{lo}", 6 * 3600, run, "geoglows")
