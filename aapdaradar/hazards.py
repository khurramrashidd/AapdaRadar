"""Weather hazards for one place, from MET Norway, NASA and GEOGLOWS data, using India's official yardsticks:

- Heatwave (IMD): considered when the day's maximum reaches 40 C in the plains, 37 C on the coast or 30 C in the hills;
  then a heatwave when it is 4.5-6.4 C above normal, severe when more than 6.4 C above; or, in absolute terms,
  a heatwave at 45 C and a severe heatwave at 47 C.
- Cold wave (IMD, plains): when the minimum is 10 C or less and 4.5-6.4 C below normal (severe: more than 6.4 C below),
  or 4 C or less (severe: 2 C or less).
- Air quality: the CPCB National AQI sub-index for PM2.5 and PM10 from 24-hour averages (an estimate from model data,
  not a CPCB station reading).
- Rivers: GEOGLOWS discharge compared with the same season in the last ten years."""

from __future__ import annotations

from datetime import date, datetime

import numpy as np

# ------------------------------------------------------------------ heat and cold
TERRAIN_MIN = {"plains": 40.0, "coast": 37.0, "hills": 30.0}


def terrain_for(elevation: float | None) -> str:
    return "hills" if (elevation or 0) >= 1000 else "plains"


def normal_for(days: list[str], past: dict, key: str = "temperature_2m_max", window: int = 7) -> list[float | None]:
    """Normal for each day: mean of the same calendar days (+-window) over the past years."""
    d = (past or {}).get("daily") or {}
    times, vals = d.get("time") or [], d.get(key) or []
    if not times or len(vals) != len(times):
        return [None] * len(days)
    doy = np.array([date.fromisoformat(t).timetuple().tm_yday for t in times])
    v = np.array([np.nan if x is None else x for x in vals], dtype=float)
    out = []
    for day in days:
        target = date.fromisoformat(day).timetuple().tm_yday
        gap = np.minimum(np.abs(doy - target), 366 - np.abs(doy - target))
        sel = v[(gap <= window) & ~np.isnan(v)]
        out.append(round(float(sel.mean()), 1) if sel.size >= 10 else None)
    return out


def heat_level(tmax: float | None, normal: float | None, terrain: str = "plains") -> str:
    """'none', 'hot', 'heatwave' or 'severe' by IMD criteria."""
    if tmax is None:
        return "none"
    if terrain == "plains" and tmax >= 47:
        return "severe"
    if terrain == "plains" and tmax >= 45:
        return "heatwave"
    if tmax < TERRAIN_MIN[terrain]:
        return "none"
    if normal is not None:
        dep = tmax - normal
        if dep > 6.4:
            return "severe"
        if dep >= 4.5:
            return "heatwave"
    return "hot"


def cold_level(tmin: float | None, normal: float | None, terrain: str = "plains") -> str:
    """'none', 'cold', 'coldwave' or 'severe' (IMD plains criteria; hills use 0 C as the start)."""
    if tmin is None:
        return "none"
    start = 0.0 if terrain == "hills" else 10.0
    if terrain != "hills":
        if tmin <= 2:
            return "severe"
        if tmin <= 4:
            return "coldwave"
    if tmin > start:
        return "none"
    if normal is not None:
        dep = normal - tmin
        if dep > 6.4:
            return "severe"
        if dep >= 4.5:
            return "coldwave"
    return "cold"


def heat_days(fc: dict, past: dict | None, terrain: str | None = None) -> list[dict]:
    d = fc.get("daily") or {}
    days = d.get("time") or []
    terrain = terrain or terrain_for(fc.get("elevation"))
    nmax = normal_for(days, past or {}, "temperature_2m_max")
    nmin = normal_for(days, past or {}, "temperature_2m_min")
    out = []
    for i, day in enumerate(days):
        tmax = (d.get("temperature_2m_max") or [None] * len(days))[i]
        tmin = (d.get("temperature_2m_min") or [None] * len(days))[i]
        out.append({"date": day, "tmax": tmax, "tmin": tmin, "feels": (d.get("apparent_temperature_max") or [None] * len(days))[i],
                    "rain": (d.get("precipitation_sum") or [None] * len(days))[i],
                    "rain_chance": (d.get("precipitation_probability_max") or [None] * len(days))[i],
                    "gust": (d.get("wind_gusts_10m_max") or [None] * len(days))[i],
                    "uv": (d.get("uv_index_max") or [None] * len(days))[i], "code": (d.get("weather_code") or [None] * len(days))[i],
                    "normal_max": nmax[i], "normal_min": nmin[i],
                    "heat": heat_level(tmax, nmax[i], terrain), "cold": cold_level(tmin, nmin[i], terrain)})
    return out


def rain_level(mm: float | None) -> str:
    """IMD daily rainfall words: heavy 64.5-115.5 mm, very heavy 115.6-204.4, extremely heavy 204.5+."""
    if mm is None or mm < 64.5:
        return "none"
    if mm < 115.6:
        return "heavy"
    if mm < 204.5:
        return "very_heavy"
    return "extreme"


def wind_level(gust: float | None) -> str:
    if gust is None or gust < 50:
        return "none"
    if gust < 75:
        return "strong"
    if gust < 118:
        return "gale"
    return "cyclonic"


# ------------------------------------------------------------------ air quality (CPCB National AQI)
AQI_BANDS = [(0, 50, "good"), (51, 100, "satisfactory"), (101, 200, "moderate"), (201, 300, "poor"), (301, 400, "very_poor"),
             (401, 500, "severe")]
PM25 = [(0, 30), (31, 60), (61, 90), (91, 120), (121, 250), (251, 380)]
PM10 = [(0, 50), (51, 100), (101, 250), (251, 350), (351, 430), (431, 510)]
AQI_COLORS = {"good": "#2E7D32", "satisfactory": "#7CB342", "moderate": "#F9A825", "poor": "#EF6C00", "very_poor": "#C62828",
              "severe": "#6A1B1A"}


def sub_index(conc: float | None, table: list[tuple[int, int]]) -> int | None:
    if conc is None or conc < 0:
        return None
    c = float(conc)
    for (blo, bhi), (ilo, ihi, _) in zip(table, AQI_BANDS, strict=True):
        if c <= bhi + 0.999:
            c = max(c, blo)
            return round(ilo + (ihi - ilo) * (c - blo) / max(bhi - blo, 1))
    return 500


def aqi_band(value: int | None) -> str | None:
    if value is None:
        return None
    return next((name for lo, hi, name in AQI_BANDS if value <= hi), "severe")


def aqi(data: dict) -> dict:
    """Today's and each coming day's 24-hour PM2.5 and PM10 averages with the National AQI (PM-only)."""
    h = (data or {}).get("hourly") or {}
    times = h.get("time") or []
    by_day: dict[str, dict[str, list[float]]] = {}
    for i, t in enumerate(times):
        d = by_day.setdefault(t[:10], {"pm2_5": [], "pm10": []})
        for k in ("pm2_5", "pm10"):
            v = (h.get(k) or [None] * len(times))[i]
            if v is not None:
                d[k].append(v)
    days = []
    for day, v in sorted(by_day.items()):
        if len(v["pm2_5"]) < 12:
            continue
        p25, p10 = float(np.mean(v["pm2_5"])), float(np.mean(v["pm10"])) if v["pm10"] else None
        s25, s10 = sub_index(p25, PM25), sub_index(p10, PM10)
        value = max(x for x in (s25, s10) if x is not None)
        days.append({"date": day, "pm2_5": round(p25), "pm10": round(p10) if p10 is not None else None, "aqi": value,
                     "band": aqi_band(value), "main": "PM2.5" if (s25 or 0) >= (s10 or 0) else "PM10"})
    now = None
    if times:
        nowkey = datetime.now().strftime("%Y-%m-%dT%H")
        idx = max((i for i, t in enumerate(times) if t[:13] <= nowkey), default=0)
        now = {k: (h.get(k) or [None])[idx] if h.get(k) else None for k in ("pm2_5", "pm10")}
    return {"days": days, "now": now}


# ------------------------------------------------------------------ rivers (GEOGLOWS)
def river_outlook(data: dict, today: date | None = None) -> dict:
    """Peak forecast discharge vs the same season over the past 10 years: 'normal', 'high' (above the 90th percentile),
    'very_high' (above the 98th) or 'extreme' (above the highest in 10 years). 'none' when no river is modelled here."""
    today = today or date.today()
    now = (data or {}).get("now") or {}
    past = (data or {}).get("past") or {}
    d, p = now.get("daily") or {}, past.get("daily") or {}
    times, vals = d.get("time") or [], d.get("river_discharge") or []
    pv = [x for x in (p.get("river_discharge") or []) if x is not None]
    if not times or not any(v for v in vals if v) or not pv:
        return {"level": "none", "series": [], "peak": None}
    series = [{"date": t, "q": v, "future": t >= today.isoformat()} for t, v in zip(times, vals, strict=False)]
    fut = [s for s in series if s["future"] and s["q"] is not None]
    peak = max(fut, key=lambda s: s["q"]) if fut else None
    pt = p.get("time") or []
    doys = {date.fromisoformat(t).timetuple().tm_yday for t in times}
    def near_season(day: str) -> bool:
        d = date.fromisoformat(day).timetuple().tm_yday
        return min(min(abs(d - x), 366 - abs(d - x)) for x in doys) <= 15

    season = [v for t, v in zip(pt, p.get("river_discharge") or [], strict=False) if v is not None and near_season(t)]
    season = season or pv
    q50, q90, q98 = (float(np.percentile(season, k)) for k in (50, 90, 98))
    qmax = float(max(pv))
    level = "normal"
    if peak:
        v = peak["q"]
        level = "extreme" if v > qmax else "very_high" if v > q98 else "high" if v > q90 else "normal"
    return {"level": level, "series": series, "peak": peak, "median": round(q50, 1), "p90": round(q90, 1), "p98": round(q98, 1),
            "max10y": round(qmax, 1), "ratio": round(peak["q"] / q50, 2) if peak and q50 > 0 else None}


WEATHER_CODES = {0: "Clear", 1: "Mainly clear", 2: "Partly cloudy", 3: "Cloudy", 45: "Fog", 48: "Fog", 51: "Drizzle", 53: "Drizzle",
                 55: "Drizzle", 61: "Rain", 63: "Rain", 65: "Heavy rain", 71: "Snow", 73: "Snow", 75: "Heavy snow", 80: "Showers",
                 81: "Showers", 82: "Violent showers", 95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Thunderstorm with hail"}


def place_risks(days: list[dict], air_now: dict, river: dict) -> list[tuple[str, str]]:
    """Short list of (kind, level) worth a warning in the next week."""
    out = []
    worst = lambda key, order: max((d[key] for d in days), key=order.index, default="none")  # noqa: E731
    h = worst("heat", ["none", "hot", "heatwave", "severe"])
    if h in ("heatwave", "severe"):
        out.append(("heat", h))
    c = worst("cold", ["none", "cold", "coldwave", "severe"])
    if c in ("coldwave", "severe"):
        out.append(("cold", c))
    r = max((rain_level(d["rain"]) for d in days), key=["none", "heavy", "very_heavy", "extreme"].index, default="none")
    if r != "none":
        out.append(("rain", r))
    w = max((wind_level(d["gust"]) for d in days), key=["none", "strong", "gale", "cyclonic"].index, default="none")
    if w in ("gale", "cyclonic"):
        out.append(("wind", w))
    band = max((x["band"] for x in air_now.get("days", [])), key=[b[2] for b in AQI_BANDS].index, default=None) if air_now else None
    if band in ("poor", "very_poor", "severe"):
        out.append(("air", band))
    if river and river.get("level") in ("high", "very_high", "extreme"):
        out.append(("river", river["level"]))
    return out
