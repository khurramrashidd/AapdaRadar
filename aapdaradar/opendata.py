"""Weather, air, river and place data from sources whose terms allow commercial use.

The rest of the app speaks one simple format (the JSON shape of Open-Meteo). `get_json(url, params)` answers those
requests from these services instead of Open-Meteo's free endpoint, which is for non-commercial use only:

- Forecast        MET Norway Locationforecast 2.0 (CC BY 4.0, commercial use allowed, needs an identifying User-Agent)
- Past weather    NASA POWER (open NASA data), about 2 to 7 days behind today
- Air forecast    NASA GEOS-CF v2 (open NASA research data) through NASA's OPeNDAP server, 0.25 degree grid
- Rivers          GEOGLOWS ECMWF Streamflow Service v2 (CC BY 4.0)
- Places          GeoNames (CC BY 4.0), bundled in data/; then OpenStreetMap Nominatim for smaller places (ODbL).
                  Nominatim's usage policy must be followed: https://operations.osmfoundation.org/policies/nominatim/
                  (one request a second for the whole app, results cached, no auto-complete, credit shown). Set
                  NOMINATIM_OFF=1 to switch it off.

With a paid Open-Meteo plan, set OPEN_METEO_API_KEY and every request goes to Open-Meteo's customer servers.
Results are cached in memory, as each service asks."""

from __future__ import annotations

import gzip
import json
import math
import re
import struct
import threading
import time
import unicodedata
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

import httpx

MET = "https://api.met.no/weatherapi/locationforecast/2.0/complete"
POWER = "https://power.larc.nasa.gov/api/temporal"
GEOS = "https://opendap.nccs.nasa.gov/dods/gmao/geos-cf/v2/fcst/aqc_tavg_1hr_glo_L1440x721_slv.latest"
RIVER = "https://geoglows.ecmwf.int/api/v2"
NOMINATIM = "https://nominatim.openstreetmap.org/search"
DATA = Path(__file__).resolve().parent.parent / "data"
UTC = timezone.utc
IST = timezone(timedelta(hours=5, minutes=30))
TTL = {"met": 3 * 3600, "power": 12 * 3600, "geos": 3 * 3600, "river": 6 * 3600, "river_past": 7 * 86400, "place": 86400}
CREDIT = ("Forecast: MET Norway (CC BY 4.0). Past weather: NASA POWER. Air quality: NASA GEOS-CF. "
          "Rivers: GEOGLOWS ECMWF Streamflow Service (CC BY 4.0). Places: GeoNames (CC BY 4.0), © OpenStreetMap contributors (ODbL).")


class SourceError(httpx.HTTPError):
    """A data service could not be reached or sent something unexpected."""


_cache: dict[tuple, tuple[float, object]] = {}
_lock = threading.Lock()
_nominatim_lock = threading.Lock()
_nominatim_next = [0.0]


def clear_cache() -> None:
    with _lock:
        _cache.clear()


def _cached(key: tuple, ttl: float, fn, transport):
    if transport is not None:  # tests
        return fn()
    with _lock:
        hit = _cache.get(key)
        if hit and time.time() - hit[0] < ttl:
            return hit[1]
    value = fn()
    with _lock:
        if len(_cache) > 800:
            for k in sorted(_cache, key=lambda x: _cache[x][0])[:200]:
                _cache.pop(k, None)
        _cache[key] = (time.time(), value)
    return value


def _request(url: str, params: dict | None, agent: str, transport, timeout: float = 30.0) -> httpx.Response:
    last = "no answer"
    for attempt in range(2):
        try:
            with httpx.Client(timeout=httpx.Timeout(timeout, connect=10.0), transport=transport, follow_redirects=True,
                              headers={"User-Agent": agent}) as c:
                r = c.get(url, params=params) if params else c.get(url)
        except httpx.HTTPError as exc:
            last = type(exc).__name__
            continue
        if r.status_code < 400:
            return r
        last = f"HTTP {r.status_code}"
        if r.status_code < 500 and r.status_code != 429:
            break
        if transport is None and attempt == 0:
            time.sleep(1.5)
    raise SourceError(f"{httpx.URL(url).host}: {last}")


def _json(url: str, params: dict | None, agent: str, transport, timeout: float = 30.0) -> dict:
    try:
        return _request(url, params, agent, transport, timeout).json()
    except ValueError as exc:
        raise SourceError(f"{httpx.URL(url).host}: unreadable answer") from exc


# ------------------------------------------------------------------ one entry point
def get_json(url: str, params: dict, *, agent: str, key: str = "", transport=None, nominatim: bool = True) -> dict:
    """Answer an Open-Meteo style request. `key` is a paid Open-Meteo key (optional)."""
    u = httpx.URL(url)
    if key:
        return _json(str(u.copy_with(host=f"customer-{u.host}")), {**params, "apikey": key}, agent, transport, 40.0)
    kind = {"api.open-meteo.com": "forecast", "archive-api.open-meteo.com": "archive", "air-quality-api.open-meteo.com": "air",
            "geocoding-api.open-meteo.com": "places", "flood-api.open-meteo.com": "flood"}[u.host]
    if kind == "places":
        return {"results": find_places(str(params.get("name", "")), int(params.get("count", 6)), params.get("countryCode") == "IN",
                                       agent, transport, nominatim)}
    lat, lon = float(params["latitude"]), float(params["longitude"])
    if kind == "forecast":
        return forecast(lat, lon, params, agent, transport)
    if kind == "archive":
        return archive(lat, lon, params, agent, transport)
    if kind == "air":
        return air(lat, lon, params, agent, transport)
    return river(lat, lon, params, agent, transport)


def _zone(lat: float, lon: float) -> timezone:
    """India uses IST; elsewhere the nearest whole hour from the longitude (only used to group hours into days)."""
    if 6 <= lat <= 37.5 and 68 <= lon <= 97.5:
        return IST
    return timezone(timedelta(hours=round(lon / 15)))


def _names(params: dict, key: str) -> list[str]:
    return [x for x in str(params.get(key, "")).split(",") if x]


def _r(v, n: int = 1):
    return None if v is None or (isinstance(v, float) and math.isnan(v)) else round(float(v), n)


# ------------------------------------------------------------------ forecast (MET Norway)
SYMBOLS = (("thunder", 95), ("heavysnowshowers", 86), ("snowshowers", 85), ("heavyrainshowers", 82), ("rainshowers", 80), ("heavysnow", 75),
           ("snow", 73), ("sleet", 67), ("heavyrain", 65), ("lightrain", 61), ("rain", 63), ("fog", 45), ("cloudy", 3), ("fair", 1), ("clearsky", 0))


def _code(symbol: str | None) -> int | None:
    if not symbol:
        return None
    s = symbol.lower()
    if "partlycloudy" in s:
        return 2
    return next((c for name, c in SYMBOLS if name in s), None)


def feels_like(t: float | None, rh: float | None, wind_ms: float | None) -> float | None:
    """Steadman's apparent temperature (Australian Bureau of Meteorology form, in the shade)."""
    if t is None or rh is None:
        return None
    e = rh / 100 * 6.105 * math.exp(17.27 * t / (237.7 + t))
    return t + 0.33 * e - 0.70 * (wind_ms or 0) - 4.0


GUST_FACTOR = 1.5  # MET Norway gives gusts only for the Nordic region; elsewhere they are estimated from the mean wind


def _met(lat: float, lon: float, agent: str, transport) -> dict:
    la, lo = round(lat, 3), round(lon, 3)
    return _cached(("met", la, lo), TTL["met"], lambda: _json(MET, {"lat": la, "lon": lo}, agent, transport), transport)


def _steps(data: dict, tz: timezone) -> list[dict]:
    """MET Norway's time series as rows: instant values, rain of the step, and 6-hour max/min blocks."""
    rows = []
    series = (data.get("properties") or {}).get("timeseries") or []
    for i, s in enumerate(series):
        t = datetime.fromisoformat(s["time"].replace("Z", "+00:00"))
        d = s.get("data") or {}
        x = (d.get("instant") or {}).get("details") or {}
        h1, h6 = d.get("next_1_hours") or {}, d.get("next_6_hours") or {}
        nxt = datetime.fromisoformat(series[i + 1]["time"].replace("Z", "+00:00")) if i + 1 < len(series) else None
        hours = (nxt - t).total_seconds() / 3600 if nxt else 0
        if h1:
            rain, step, sym = (h1.get("details") or {}).get("precipitation_amount"), 1, (h1.get("summary") or {}).get("symbol_code")
        else:
            rain, step, sym = (h6.get("details") or {}).get("precipitation_amount"), 6, (h6.get("summary") or {}).get("symbol_code")
        b = h6.get("details") or {}
        temp, rh, wind = x.get("air_temperature"), x.get("relative_humidity"), x.get("wind_speed")
        rows.append({"t": t.astimezone(tz), "utc": t, "hours": hours, "temp": temp, "rh": rh, "wind": wind, "dir": x.get("wind_from_direction"),
                     "feels": x.get("apparent_temperature", feels_like(temp, rh, wind)), "dew": x.get("dew_point_temperature"),
                     "cloud": x.get("cloud_area_fraction"), "pressure": x.get("air_pressure_at_sea_level"), "uv": x.get("ultraviolet_index_clear_sky"),
                     "gust": x.get("wind_speed_of_gust"), "rain": rain, "step": step, "code": _code(sym),
                     "max6": b.get("air_temperature_max"), "min6": b.get("air_temperature_min")})
    if not rows:
        raise SourceError("api.met.no: empty forecast")
    return rows


def _station_pressure(sea_level: float | None, elevation: float, temp: float | None) -> float | None:
    if sea_level is None:
        return None
    return sea_level * math.exp(-elevation / (29.263 * ((temp if temp is not None else 20) + 273.15)))


def forecast(lat: float, lon: float, params: dict, agent: str, transport=None) -> dict:
    """Up to 9 days. "Today" covers the hours still to come. No rain probability is available outside the Nordic region."""
    data = _met(lat, lon, agent, transport)
    tz = _zone(lat, lon)
    rows = _steps(data, tz)
    coords = (data.get("geometry") or {}).get("coordinates") or []
    elevation = float(coords[2]) if len(coords) > 2 else 0.0
    kmh = str(params.get("wind_speed_unit", "kmh")) == "kmh"
    w = 3.6 if kmh else 1.0
    n = int(params.get("forecast_days", 7))
    out: dict = {"latitude": lat, "longitude": lon, "elevation": round(elevation), "source": "MET Norway"}
    if params.get("daily"):
        out["daily"] = _daily(rows, _names(params, "daily"), n, w)
    if params.get("hourly"):
        out["hourly"] = _hourly(rows, _names(params, "hourly"), n, w, elevation)
        if int(params.get("past_days", 0)):
            _add_past(out["hourly"], lat, lon, int(params["past_days"]), params, agent, transport)
    if params.get("current"):
        r = rows[0]
        vals = {"temperature_2m": _r(r["temp"]), "relative_humidity_2m": _r(r["rh"], 0), "apparent_temperature": _r(r["feels"]),
                "wind_speed_10m": _r(None if r["wind"] is None else r["wind"] * w), "weather_code": r["code"]}
        out["current"] = {"time": r["t"].strftime("%Y-%m-%dT%H:%M"), **{k: vals.get(k) for k in _names(params, "current")}}
    return out


def _daily(rows: list[dict], names: list[str], n: int, w: float) -> dict:
    days: dict[date, dict[str, list]] = {}
    end = rows[-1]["utc"]
    for r in rows:
        d = days.setdefault(r["t"].date(), {k: [] for k in ("temp", "rh", "wind", "feels", "uv", "rain", "code", "gust")})
        for k in ("temp", "rh", "wind", "feels", "uv", "gust"):
            if r[k] is not None:
                d[k].append(r[k])
        block = r["max6"] is not None and r["utc"].hour % 6 == 0
        mid = (r["t"] + timedelta(hours=3)).date()  # the day that holds most of the 6-hour block
        if block:
            days.setdefault(mid, {k: [] for k in d})["temp"] += [r["max6"], r["min6"]]
        if r["rain"] is not None:
            days.setdefault(mid if r["step"] == 6 else r["t"].date(), {k: [] for k in d})["rain"].append(r["rain"])
        if r["code"] is not None and 6 <= r["t"].hour <= 21:
            d["code"].append(r["code"])
    keep = []
    for day in sorted(days):
        full = end.astimezone(rows[0]["t"].tzinfo) >= datetime.combine(day, datetime.min.time(), rows[0]["t"].tzinfo) + timedelta(hours=20)
        if days[day]["temp"] and full:
            keep.append(day)
    keep = keep[:n]

    def col(name: str, day: date):
        d = days[day]
        if name == "temperature_2m_max":
            return _r(max(d["temp"]))
        if name == "temperature_2m_min":
            return _r(min(d["temp"]))
        if name == "apparent_temperature_max":
            return _r(max(d["feels"])) if d["feels"] else None
        if name == "relative_humidity_2m_min":
            return _r(min(d["rh"]), 0) if d["rh"] else None
        if name == "precipitation_sum":
            return _r(sum(d["rain"])) if d["rain"] else None
        if name == "wind_gusts_10m_max":
            v = max(d["gust"]) if d["gust"] else max(d["wind"]) * GUST_FACTOR if d["wind"] else None
            return None if v is None else _r(v * w)
        if name == "uv_index_max":
            return _r(max(d["uv"])) if d["uv"] else None
        if name == "weather_code":
            return max(d["code"]) if d["code"] else None
        return None  # precipitation_probability_max: not published outside the Nordic region
    return {"time": [d.isoformat() for d in keep], **{k: [col(k, d) for d in keep] for k in names}}


def _hourly(rows: list[dict], names: list[str], n: int, w: float, elevation: float) -> dict:
    """Hourly values; the 6-hourly part is interpolated in time (rain is spread evenly over its 6 hours)."""
    tz = rows[0]["t"].tzinfo
    start = datetime.combine(rows[0]["t"].date(), datetime.min.time(), tz)
    now = datetime.now(UTC).astimezone(tz).replace(minute=0, second=0, microsecond=0)
    first = rows[0]["t"].replace(minute=0)
    get = {"temperature_2m": lambda r: r["temp"], "relative_humidity_2m": lambda r: r["rh"], "dew_point_2m": lambda r: r["dew"],
           "apparent_temperature": lambda r: r["feels"], "cloud_cover": lambda r: r["cloud"],
           "uv_index": lambda r: r["uv"],
           "wind_speed_10m": lambda r: None if r["wind"] is None else r["wind"] * w,
           "surface_pressure": lambda r: _station_pressure(r["pressure"], elevation, r["temp"])}
    hours, vals = [], {k: [] for k in names}
    t = min(first, max(now, start)) if first - now < timedelta(hours=3) else first
    stop = min(start + timedelta(days=n), rows[-1]["t"])
    i = 0
    while t < stop:
        while i + 1 < len(rows) and rows[i + 1]["t"] <= t + timedelta(minutes=30):
            i += 1
        a, b = rows[i], rows[min(i + 1, len(rows) - 1)]
        f = 0.0 if a["step"] == 1 or b is a or t < a["t"] else min(1.0, max(0.0, (t - a["t"]).total_seconds() / max(a["hours"] * 3600, 1)))
        hours.append(t.strftime("%Y-%m-%dT%H:%M"))
        for k in names:
            if k == "precipitation":
                v = None if a["rain"] is None else a["rain"] / a["step"]
                vals[k].append(_r(v, 2))
            elif k == "wind_direction_10m":
                vals[k].append(_r(a["dir"], 0))
            elif k in get:
                x, y = get[k](a), get[k](b)
                vals[k].append(_r(x if y is None or x is None else x + (y - x) * f))
            else:
                vals[k].append(None)  # not in this source (sunshine, for one)
        t += timedelta(hours=1)
    return {"time": hours, **vals}


def _add_past(hourly: dict, lat: float, lon: float, days: int, params: dict, agent: str, transport) -> None:
    """Put NASA POWER hours before the forecast where they exist (POWER is 2 to 3 days behind)."""
    tz = _zone(lat, lon)
    today = datetime.now(UTC).astimezone(tz).date()
    try:
        past = archive(lat, lon, {**params, "daily": "", "start_date": (today - timedelta(days=days)).isoformat(), "end_date": today.isoformat()},
                       agent, transport)["hourly"]
    except (SourceError, KeyError):
        return
    first = hourly["time"][0] if hourly["time"] else "9999"
    names = [k for k in hourly if k != "time"]
    keep = [i for i, t in enumerate(past["time"]) if t < first and any(past[k][i] is not None for k in names if k in past)]
    for k in names:
        hourly[k] = [past[k][i] if k in past else None for i in keep] + hourly[k]
    hourly["time"] = [past["time"][i] for i in keep] + hourly["time"]


# ------------------------------------------------------------------ past weather (NASA POWER)
P_HOURLY = {"temperature_2m": "T2M", "relative_humidity_2m": "RH2M", "dew_point_2m": "T2MDEW", "precipitation": "PRECTOTCORR",
            "cloud_cover": "CLOUD_AMT", "wind_speed_10m": "WS10M", "wind_direction_10m": "WD10M", "surface_pressure": "PS",
            "shortwave_radiation": "ALLSKY_SFC_SW_DWN"}
P_DAILY = {"temperature_2m_max": "T2M_MAX", "temperature_2m_min": "T2M_MIN", "precipitation_sum": "PRECTOTCORR"}


def _power(kind: str, lat: float, lon: float, start: date, end: date, names: list[str], agent: str, transport) -> dict[str, dict[str, float]]:
    params = {"parameters": ",".join(dict.fromkeys(names)), "community": "RE", "latitude": round(lat, 2), "longitude": round(lon, 2),
              "start": start.strftime("%Y%m%d"), "end": end.strftime("%Y%m%d"), "format": "JSON"}
    if kind == "hourly":
        params["time-standard"] = "UTC"
    key = ("power", kind, *params.values())
    data = _cached(key, TTL["power"], lambda: _json(f"{POWER}/{kind}/point", params, agent, transport, 60.0), transport)
    try:
        return data["properties"]["parameter"]
    except (KeyError, TypeError) as exc:
        raise SourceError("power.larc.nasa.gov: unexpected answer") from exc


def _good(v):
    return None if v is None or v <= -900 else v


def archive(lat: float, lon: float, params: dict, agent: str, transport=None) -> dict:
    start, end = date.fromisoformat(params["start_date"]), date.fromisoformat(params["end_date"])
    out: dict = {"latitude": lat, "longitude": lon, "source": "NASA POWER"}
    if params.get("daily"):
        names = _names(params, "daily")
        got = _power("daily", lat, lon, start, end, [P_DAILY[n] for n in names if n in P_DAILY], agent, transport)
        days = sorted({d for v in got.values() for d in v})
        out["daily"] = {"time": [f"{d[:4]}-{d[4:6]}-{d[6:8]}" for d in days],
                        **{n: [_r(_good((got.get(P_DAILY.get(n, "")) or {}).get(d))) for d in days] for n in names}}
    if params.get("hourly"):
        tz = _zone(lat, lon)
        names = _names(params, "hourly")
        w = 3.6 if str(params.get("wind_speed_unit", "kmh")) == "kmh" else 1.0
        got = _power("hourly", lat, lon, start - timedelta(days=1), end, list(P_HOURLY.values()), agent, transport)
        stamps = sorted({d for v in got.values() for d in v})
        shift = tz.utcoffset(None)
        half = timedelta(minutes=shift.total_seconds() / 60 % 60)  # India is 5:30 ahead: UTC hour h is stored as h+5:00 IST
        times, vals = [], {k: [] for k in names}
        for s in stamps:
            t = datetime.strptime(s, "%Y%m%d%H") + shift - half
            if not (start <= t.date() <= end):
                continue
            raw = {k: _good((got.get(p) or {}).get(s)) for k, p in P_HOURLY.items()}
            if raw["surface_pressure"] is not None:
                raw["surface_pressure"] *= 10  # kPa to hPa
            raw["apparent_temperature"] = feels_like(raw["temperature_2m"], raw["relative_humidity_2m"], raw["wind_speed_10m"])
            if raw["wind_speed_10m"] is not None:
                raw["wind_speed_10m"] *= w
            times.append(t.strftime("%Y-%m-%dT%H:%M"))
            for k in names:
                vals[k].append(_r(raw.get(k), 2 if k == "precipitation" else 1))
        out["hourly"] = {"time": times, **vals}
    return out


# ------------------------------------------------------------------ air quality forecast (NASA GEOS-CF)
G_VARS = {"pm2_5": "pm25_rh35", "pm10": "pm10_rh35", "nitrogen_dioxide": "no2", "ozone": "o3", "carbon_monoxide": "co", "sulphur_dioxide": "so2"}
MOLAR = {"nitrogen_dioxide": 46.006, "ozone": 47.998, "carbon_monoxide": 28.010, "sulphur_dioxide": 64.066}
MONTHS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}


def _grads_time(text: str) -> datetime:
    """'12:30z22nov2019' or '00z01jan2018' to a UTC datetime."""
    m = re.match(r"(\d{1,2})(?::(\d{2}))?z(\d{1,2})([a-z]{3})(\d{4})", text.strip().lower())
    if not m:
        raise SourceError("opendap.nccs.nasa.gov: unreadable time")
    return datetime(int(m[5]), MONTHS[m[4]], int(m[3]), int(m[1]), int(m[2] or 0), tzinfo=UTC)


def parse_ascii(text: str, var: str) -> list[float]:
    """Values of one variable from the OPeNDAP server's .ascii answer ("name, [n][1][1][1]" then "[i][j][k], value")."""
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if ln.strip().startswith(f"{var},")), None)
    if start is None:
        raise SourceError("opendap.nccs.nasa.gov: the variable is missing in the answer")
    out = []
    for ln in lines[start + 1:]:
        ln = ln.strip()
        if not ln:
            if out:
                break
            continue
        if not ln.startswith("["):
            break
        out.append(float(ln.rsplit(",", 1)[1]))
    return out


def parse_dods(body: bytes) -> list[float]:
    """Values from the server's binary .dods answer: a text header, "Data:", the length twice, then big-endian floats."""
    at = body.find(b"\nData:")
    if at < 0:
        raise SourceError("opendap.nccs.nasa.gov: unexpected answer")
    at = body.index(b"\n", at + 1) + 1
    n, again = struct.unpack_from(">II", body, at)
    if n != again or n > 5000 or len(body) < at + 8 + 4 * n:
        raise SourceError("opendap.nccs.nasa.gov: unexpected answer")
    return list(struct.unpack_from(f">{n}f", body, at + 8))


def _geos_values(var: str, n: int, y: int, x: int, agent: str, transport) -> list[float]:
    """The binary form first (what OPeNDAP programs use), then the text form."""
    try:
        q = f"{var}.{var}[0:1:{n - 1}][0:1:0][{y}:1:{y}][{x}:1:{x}]"
        return parse_dods(_request(f"{GEOS}.dods?{q}", None, agent, transport, 60.0).content)
    except (SourceError, struct.error):
        return parse_ascii(_request(f"{GEOS}.ascii?{var}[0:{n - 1}][0][{y}][{x}]", None, agent, transport, 60.0).text, var)


def _geos_meta(agent: str, transport) -> tuple[datetime, int]:
    def run():
        das = _request(f"{GEOS}.das", None, agent, transport, 40.0).text
        m = re.search(r'grads_min\s+"([^"]+)"', das) or re.search(r'time \{.*?minimum\s+"([^"]+)"', das, re.S)
        size = re.search(r'time \{.*?grads_size\s+"(\d+)"', das, re.S)
        if not m:
            raise SourceError("opendap.nccs.nasa.gov: unexpected description")
        return _grads_time(m[1]), int(size[1]) if size else 120
    return _cached(("geos-meta",), 3600, run, transport)


def _geos_series(lat: float, lon: float, names: list[str], agent: str, transport) -> tuple[datetime, dict[str, list]]:
    y, x = round((lat + 90) / 0.25), round((lon + 180) / 0.25) % 1440
    t0, n = _geos_meta(agent, transport)

    def run():
        out = {}
        for name in names:
            var = G_VARS[name]
            vals = [None if v > 1e14 or math.isnan(v) else v for v in _geos_values(var, n, y, x, agent, transport)]
            if name in MOLAR:  # mol/mol to ug/m3 at 25 C and 1 atm
                vals = [None if v is None else v * 1e9 * MOLAR[name] / 24.45 for v in vals]
            out[name] = [_r(v) for v in vals]
        return out
    return t0, _cached(("geos", t0, y, x, *names), TTL["geos"], run, transport)


def air(lat: float, lon: float, params: dict, agent: str, transport=None) -> dict:
    """Hourly PM2.5, PM10 and gases for the coming 4 to 5 days, and the hours of the run that are already past.
    There is no long archive here: a request for older dates (start_date) comes back empty."""
    names = _names(params, "hourly")
    if params.get("start_date"):
        return {"hourly": {"time": [], **{k: [] for k in names}}, "source": "none"}
    tz = _zone(lat, lon)
    want = [k for k in names if k in G_VARS]
    t0, got = _geos_series(lat, lon, want, agent, transport)
    today = datetime.now(UTC).astimezone(tz).date()
    lo = today - timedelta(days=int(params.get("past_days", 0)))
    hi = today + timedelta(days=int(params.get("forecast_days", 5)))
    size = max((len(v) for v in got.values()), default=0)
    times, vals = [], {k: [] for k in names}
    for i in range(size):
        t = (t0 + timedelta(hours=i)).astimezone(tz).replace(minute=0)
        if lo <= t.date() < hi:
            times.append(t.strftime("%Y-%m-%dT%H:%M"))
            for k in names:
                vals[k].append(got[k][i] if k in got and i < len(got[k]) else None)
    return {"latitude": lat, "longitude": lon, "source": "NASA GEOS-CF", "hourly": {"time": times, **vals}}


# ------------------------------------------------------------------ rivers (GEOGLOWS)
def _day_means(times: list[str], values: list) -> tuple[list[str], list[float]]:
    days: dict[str, list[float]] = {}
    for t, v in zip(times, values, strict=False):
        try:
            f = float(v)
        except (TypeError, ValueError):
            continue
        if f >= 0 and not math.isnan(f):
            days.setdefault(str(t)[:10], []).append(f)
    keys = sorted(days)
    return keys, [round(sum(days[k]) / len(days[k]), 2) for k in keys]


def river_id(lat: float, lon: float, agent: str, transport=None) -> int:
    la, lo = round(lat, 3), round(lon, 3)
    data = _cached(("river-id", la, lo), 30 * 86400, lambda: _json(f"{RIVER}/getriverid", {"lat": la, "lon": lo}, agent, transport, 40.0), transport)
    try:
        return int(data["river_id"])
    except (KeyError, TypeError, ValueError) as exc:
        raise SourceError("geoglows.ecmwf.int: no river found") from exc


def river(lat: float, lon: float, params: dict, agent: str, transport=None) -> dict:
    """Daily mean discharge (m3/s) of the nearest modelled river: a 15-day forecast, or the past between two dates."""
    rid = river_id(lat, lon, agent, transport)
    if params.get("start_date"):
        q = {"format": "json", "start_date": str(params["start_date"]).replace("-", ""), "end_date": str(params["end_date"]).replace("-", "")}
        data = _cached(("river-past", rid, *q.values()), TTL["river_past"],
                       lambda: _json(f"{RIVER}/retrospectivedaily/{rid}", q, agent, transport, 90.0), transport)
        days, vals = _day_means(data.get("datetime") or [], data.get(str(rid)) or [])
        keep = [i for i, d in enumerate(days) if str(params["start_date"]) <= d <= str(params["end_date"])]
        days, vals = [days[i] for i in keep], [vals[i] for i in keep]
    else:
        data = _cached(("river", rid), TTL["river"], lambda: _json(f"{RIVER}/forecaststats/{rid}", {"format": "json"}, agent, transport, 60.0), transport)
        days, vals = _day_means(data.get("datetime") or [], data.get("flow_med") or data.get("flow_avg") or [])
    return {"latitude": lat, "longitude": lon, "source": "GEOGLOWS", "river_id": rid, "daily": {"time": days, "river_discharge": vals}}


# ------------------------------------------------------------------ places (GeoNames, then OpenStreetMap)
def fold(text: str) -> str:
    """Lower case, no accents on Latin letters, single spaces. Hindi and Urdu letters stay as they are."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not 0x300 <= ord(c) <= 0x36F)
    return " ".join(text.lower().replace("-", " ").split())


@lru_cache(maxsize=2)
def _places(file: str) -> list[tuple]:
    path = DATA / file
    if not path.exists():
        return []
    rows = json.loads(gzip.decompress(path.read_bytes()).decode("utf-8"))["places"]
    return [(fold(r[0]), tuple(fold(x) for x in r[5].split("|") if x), r) for r in rows]


def _search(rows: list[tuple], q: str, count: int) -> list[tuple[int, list]]:
    hits = []
    for name, alts, row in rows:
        if name == q:
            rank = 0
        elif q in alts:
            rank = 1
        elif name.startswith(q):
            rank = 2
        elif len(q) >= 4 and (f" {q}" in name or any(a.startswith(q) for a in alts)):
            rank = 3
        else:
            continue
        hits.append((rank, row))
    hits.sort(key=lambda h: (h[0], -h[1][4]))
    return hits[:count]


def _nominatim(name: str, count: int, india: bool, agent: str, transport) -> list[dict]:
    params = {"q": name, "format": "jsonv2", "limit": min(count, 10), "addressdetails": 1, "accept-language": "en"}
    if india:
        params["countrycodes"] = "in"

    def run():
        with _nominatim_lock:  # the policy allows one request a second for the whole app
            wait = _nominatim_next[0] - time.monotonic()
            if wait > 0 and transport is None:
                time.sleep(min(wait, 5))
            _nominatim_next[0] = time.monotonic() + 1.1
            rows = _json(NOMINATIM, params, agent, transport, 15.0)
        out = []
        for r in rows if isinstance(rows, list) else []:
            a = r.get("address") or {}
            out.append({"name": r.get("name") or str(r.get("display_name", "")).split(",")[0], "latitude": float(r["lat"]), "longitude": float(r["lon"]),
                        "country_code": str(a.get("country_code", "")).upper(), "admin1": a.get("state", ""),
                        "admin2": a.get("state_district") or a.get("county", ""), "source": "openstreetmap"})
        return out
    return _cached(("nominatim", fold(name), count, india), TTL["place"], run, transport)


def find_places(name: str, count: int = 6, india: bool = True, agent: str = "", transport=None, nominatim: bool = True) -> list[dict]:
    q = fold(name)
    if len(q) < 2:
        return []
    base, _, state = q.partition(",")
    base, state = base.strip(), state.strip()
    found = [(r, row, "IN") for r, row in _search(_places("places_in.json.gz"), base, 200 if state else count)]
    if state:
        found = [f for f in found if fold(f[1][1]).startswith(state)] or found
    if not india:
        found += [(r, row, row[1]) for r, row in _search(_places("places_world.json.gz"), base, count)]
        found.sort(key=lambda f: (f[0], -f[1][4]))
    out = [{"name": row[0], "latitude": row[2], "longitude": row[3], "country_code": cc, "admin1": row[1] if cc == "IN" else "", "admin2": "",
            "population": row[4], "source": "geonames"} for _, row, cc in found[:count]]
    if (not found or found[0][0] > 1) and nominatim:  # no exact match in the bundled list: a village or a locality
        try:
            more = _nominatim(name.strip(), count, india, agent, transport)
        except SourceError:
            more = []
        out = [m for m in more if not any(abs(m["latitude"] - o["latitude"]) + abs(m["longitude"] - o["longitude"]) < 0.05 for o in out)] + out
    return out[:count]


# ------------------------------------------------------------------ live check (python -m <package>.opendata)
def check(agent: str, lat: float = 19.033, lon: float = 73.03) -> list[tuple[str, bool, str]]:
    """Ask every service once and say what came back."""
    today = datetime.now(UTC).date()
    jobs = {
        "Forecast (MET Norway)": lambda: "max tomorrow {} C".format(forecast(lat, lon, {"daily": "temperature_2m_max"}, agent)["daily"]["temperature_2m_max"][1]),
        "Past weather (NASA POWER)": lambda: "{} days".format(len(archive(lat, lon, {
            "daily": "temperature_2m_max", "start_date": str(today - timedelta(days=20)), "end_date": str(today - timedelta(days=8))}, agent)["daily"]["time"])),
        "Air quality (NASA GEOS-CF)": lambda: "{} hours, PM2.5 now about {}".format(*(lambda h: (len(h["time"]), h["pm2_5"][len(h["time"]) // 4]))(
            air(lat, lon, {"hourly": "pm2_5", "past_days": 1}, agent)["hourly"])),
        "Rivers (GEOGLOWS)": lambda: "{} forecast days".format(len(river(lat, lon, {}, agent)["daily"]["time"])),
        "Places (GeoNames, built in)": lambda: find_places("Panvel", 1, True, agent, nominatim=False)[0]["name"],
        "Places (OpenStreetMap)": lambda: _nominatim("Kharghar", 1, True, agent, None)[0]["name"],
    }
    out = []
    for name, job in jobs.items():
        try:
            out.append((name, True, str(job())))
        except Exception as exc:  # noqa: BLE001 - the whole point is to report it
            out.append((name, False, f"{type(exc).__name__}: {str(exc)[:160]}"))
    return out


if __name__ == "__main__":
    from .net import USER_AGENT

    for label, good, note in check(USER_AGENT):
        print(f"{'OK  ' if good else 'FAIL'} {label}: {note}")
