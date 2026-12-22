"""Geography: distances, India's states and districts (official outline), point-in-polygon lookups and seismic zones.

Boundaries: DataMeet community India boundaries (CC BY 2.5 India), simplified, in data/india/."""

from __future__ import annotations

import gzip
import json
import math
from dataclasses import dataclass
from functools import lru_cache

from . import DATA

EARTH_KM = 6371.0088
INDIA_BBOX = (66.0, 5.0, 99.0, 38.5)  # lon_min, lat_min, lon_max, lat_max: India and its neighbours' border regions
SOUTH_ASIA_BBOX = (60.0, -2.0, 101.0, 40.0)


def km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in km (haversine)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_KM * math.asin(min(1.0, math.sqrt(a)))


def bearing(lat1: float, lon1: float, lat2: float, lon2: float) -> str:
    """Compass direction from point 1 to point 2 (N, NE, ...)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    deg = (math.degrees(math.atan2(x, y)) + 360) % 360
    return ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][int((deg + 22.5) // 45) % 8]


def in_bbox(lat: float, lon: float, bbox: tuple[float, float, float, float]) -> bool:
    return bbox[0] <= lon <= bbox[2] and bbox[1] <= lat <= bbox[3]


def box_around(lat: float, lon: float, radius_km: float) -> tuple[float, float, float, float]:
    dlat = radius_km / 111.2
    dlon = radius_km / max(1e-6, 111.2 * math.cos(math.radians(lat)))
    return (lon - dlon, lat - dlat, lon + dlon, lat + dlat)


# ------------------------------------------------------------------ India
@lru_cache(maxsize=1)
def index() -> dict:
    return json.loads((DATA / "india" / "index.json").read_text(encoding="utf-8"))


def states() -> list[str]:
    return sorted(index()["states"])


def state_info(state: str) -> dict | None:
    return index()["states"].get(state)


def districts(state: str) -> list[dict]:
    info = state_info(state)
    return sorted(info["districts"], key=lambda d: d["name"]) if info else []


def district_info(state: str, district: str) -> dict | None:
    return next((d for d in districts(state) if d["name"] == district), None)


@lru_cache(maxsize=1)
def states_geojson() -> dict:
    return json.loads((DATA / "india" / "states.geojson").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def india_geojson() -> dict:
    return json.loads((DATA / "india" / "india.geojson").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def districts_geojson() -> dict:
    with gzip.open(DATA / "india" / "districts.geojson.gz", "rt", encoding="utf-8") as fh:
        return json.load(fh)


def state_districts_geojson(state: str) -> dict:
    return {"type": "FeatureCollection",
            "features": [f for f in districts_geojson()["features"] if f["properties"]["state"] == state]}


@lru_cache(maxsize=1)
def _shapes():
    """Prepared shapely shapes for fast point lookups: [(state, district, geom)], {state: geom}, india."""
    from shapely import prepare
    from shapely.geometry import shape

    dist = []
    for f in districts_geojson()["features"]:
        g = shape(f["geometry"])
        prepare(g)
        dist.append((f["properties"]["state"], f["properties"]["district"], g))
    st = {}
    for f in states_geojson()["features"]:
        g = shape(f["geometry"])
        prepare(g)
        st[f["properties"]["state"]] = g
    india = shape(india_geojson()["features"][0]["geometry"])
    prepare(india)
    return dist, st, india


@dataclass
class Where:
    state: str | None
    district: str | None
    in_india: bool


def locate(lat: float, lon: float) -> Where:
    """Which Indian state and district a point is in (None outside India). Points just off the coast
    (within ~10 km) are given to the nearest district."""
    from shapely.geometry import Point

    if not in_bbox(lat, lon, (67.0, 5.5, 98.5, 37.5)):
        return Where(None, None, False)
    dist, st, india = _shapes()
    pt = Point(lon, lat)
    for s, d, g in dist:
        if g.contains(pt):
            return Where(s, d, True)
    best, best_d = None, 0.1  # degrees, about 10 km
    for s, d, g in dist:
        dd = g.distance(pt)
        if dd < best_d:
            best, best_d = (s, d), dd
    if best:
        return Where(best[0], best[1], True)
    for s, g in st.items():
        if g.contains(pt):
            return Where(s, None, True)
    return Where(None, None, bool(india.contains(pt)))


def in_state(lat: float, lon: float, state: str) -> bool:
    return locate(lat, lon).state == state


def in_district(lat: float, lon: float, state: str, district: str) -> bool:
    w = locate(lat, lon)
    return w.state == state and w.district == district


def state_bbox(state: str) -> tuple[float, float, float, float] | None:
    info = state_info(state)
    return tuple(info["bbox"]) if info else None


# ------------------------------------------------------------------ seismic zones
@lru_cache(maxsize=1)
def zones() -> dict:
    return json.loads((DATA / "zones.json").read_text(encoding="utf-8"))


ZONE_ORDER = {"II": 2, "III": 3, "IV": 4, "V": 5}


def zone_at(lat: float, lon: float) -> dict:
    """Seismic zone (IS 1893 Part 1: 2016) from the nearest town on the official BIS list.
    Returns zone, the town, its distance, and how sure the match is."""
    z = zones()
    best = min(z["towns"], key=lambda t: km(lat, lon, t["lat"], t["lon"]))
    d = km(lat, lon, best["lat"], best["lon"])
    near = sorted(z["towns"], key=lambda t: km(lat, lon, t["lat"], t["lon"]))[:3]
    zones_near = {t["zone"] for t in near if km(lat, lon, t["lat"], t["lon"]) < 150}
    sure = "high" if d < 40 else "medium" if d < 120 and len(zones_near) <= 1 else "low"
    higher = max((t["zone"] for t in near if km(lat, lon, t["lat"], t["lon"]) < 120), key=lambda x: ZONE_ORDER[x], default=best["zone"])
    return {"zone": best["zone"], "town": best["town"], "town_state": best["state"], "km": round(d), "sure": sure,
            "nearby_higher": higher if ZONE_ORDER[higher] > ZONE_ORDER[best["zone"]] else None,
            "info": z["zones"][best["zone"]], "code": z["code"]}


def zone_of_town(name: str) -> dict | None:
    name = name.strip().lower()
    return next((t for t in zones()["towns"] if name in t["town"].lower()), None)
