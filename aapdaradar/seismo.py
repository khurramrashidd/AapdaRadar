"""Earthquake science and machine learning, all on the live list:

- Energy: log10 E (joules) = 1.5 M + 4.8 (Gutenberg-Richter energy relation).
- Shaking at a place: Allen, Wald and Worden (2012) intensity prediction equation for active crustal regions
  (hypocentral version, as implemented in OpenQuake's AllenEtAl2012Rhypo). Estimates only; real shaking depends on soil.
- Hot zones: DBSCAN on great-circle distances (haversine), so groups follow the faults instead of a fixed number.
- Unusual quakes: Isolation Forest on strength, depth and remoteness, with a plain reason for each (perturbation).
- Region trends: Gutenberg-Richter b-value by maximum likelihood (Aki 1965, Utsu), completeness by maximum curvature
  (+0.2), uncertainty after Shi and Bolt (1982).
- Aftershocks: Reasenberg and Jones (1989) model with their generic parameters (a = -1.67, b = 0.91, p = 1.08,
  c = 0.05 day), with the a-value updated from the aftershocks seen so far."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import UTC, datetime

import numpy as np

from . import geo
from .sources import parse_time

# ------------------------------------------------------------------ energy
TNT_TON_J = 4.184e9


def energy_j(mag: float) -> float:
    return 10 ** (1.5 * mag + 4.8)


def energy_text(joules: float) -> str:
    tons = joules / TNT_TON_J
    if tons >= 1e6:
        return f"{tons / 1e6:,.1f} megatons of TNT"
    if tons >= 1e3:
        return f"{tons / 1e3:,.1f} kilotons of TNT"
    return f"{tons:,.0f} tons of TNT"


def times_stronger(m1: float, m2: float) -> float:
    """How many times more energy a magnitude m1 quake releases than m2."""
    return 10 ** (1.5 * (m1 - m2))


# ------------------------------------------------------------------ shaking (MMI)
AWW12 = {"c0": 2.085, "c1": 1.428, "c2": -1.402, "c4": 0.078, "m1": -0.209, "m2": 2.042, "s1": 0.82, "s2": 0.37, "s3": 22.9}
MMI_NAMES = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]
MMI_TEXT = {
    1: ("Not felt", "महसूस नहीं", "محسوس نہیں"),
    2: ("Weak", "हल्का", "ہلکا"),
    3: ("Weak, felt indoors by some", "हल्का, कुछ लोगों को घर के अंदर महसूस", "ہلکا، کچھ لوگوں کو گھر کے اندر محسوس"),
    4: ("Light: felt by many, windows rattle", "मंद: कई लोगों को महसूस, खिड़कियाँ खड़कती हैं", "مدھم: کئی لوگوں کو محسوس، کھڑکیاں کھڑکتی ہیں"),
    5: ("Moderate: felt by nearly all, things fall", "मध्यम: लगभग सबको महसूस, चीज़ें गिरती हैं", "درمیانہ: تقریباً سب کو محسوس، چیزیں گرتی ہیں"),
    6: ("Strong: some plaster falls, light damage", "तेज़: कुछ प्लास्टर गिरता है, हल्का नुक़सान", "تیز: کچھ پلستر گرتا ہے، ہلکا نقصان"),
    7: ("Very strong: damage to weak buildings", "बहुत तेज़: कमज़ोर इमारतों को नुक़सान", "بہت تیز: کمزور عمارتوں کو نقصان"),
    8: ("Severe: heavy damage to weak buildings", "गंभीर: कमज़ोर इमारतों को भारी नुक़सान", "شدید: کمزور عمارتوں کو بھاری نقصان"),
    9: ("Violent: damage even to strong buildings", "प्रचंड: मज़बूत इमारतों को भी नुक़सान", "پرتشدد: مضبوط عمارتوں کو بھی نقصان"),
    10: ("Extreme: most buildings destroyed", "अत्यधिक: ज़्यादातर इमारतें नष्ट", "انتہائی: زیادہ تر عمارتیں تباہ"),
}


def mmi_at(mag: float, epi_km: float, depth_km: float = 10.0) -> tuple[float, float]:
    """Estimated Modified Mercalli intensity and its standard deviation at an epicentral distance."""
    c = AWW12
    rh = math.sqrt(epi_km ** 2 + max(depth_km, 1.0) ** 2)
    rm = c["m1"] + c["m2"] * math.exp(mag - 5.0)
    val = c["c0"] + c["c1"] * mag + c["c2"] * math.log(math.sqrt(rh ** 2 + rm ** 2))
    if rh > 50:
        val += c["c4"] * math.log(rh / 50.0)
    sigma = c["s1"] + c["s2"] / (1.0 + (rh / c["s3"]) ** 2)
    return max(1.0, min(10.0, val)), sigma


def mmi_level(mmi: float) -> int:
    return int(max(1, min(10, math.floor(mmi + 0.5))))


def mmi_label(mmi: float, lang: str = "en") -> str:
    lv = mmi_level(mmi)
    return f"{MMI_NAMES[lv]} · {MMI_TEXT[lv][{'en': 0, 'hi': 1, 'ur': 2}.get(lang, 0)]}"


def felt_radius_km(mag: float, depth_km: float = 10.0, level: float = 3.0) -> float:
    """Distance out to which the estimated intensity stays at or above `level` (3 = weak, felt by some)."""
    if mmi_at(mag, 0, depth_km)[0] < level:
        return 0.0
    lo, hi = 0.0, 3000.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if mmi_at(mag, mid, depth_km)[0] >= level:
            lo = mid
        else:
            hi = mid
    return round(lo)


def shaking_at(lat: float, lon: float, quakes: list[dict], min_mmi: float = 2.0) -> list[dict]:
    """Every quake that may have been felt at a place, strongest estimated shaking first."""
    out = []
    for q in quakes:
        d = geo.km(lat, lon, q["lat"], q["lon"])
        if d > 2500:
            continue
        m, s = mmi_at(q["mag"], d, q["depth"])
        if m >= min_mmi:
            out.append({**q, "dist_km": round(d), "dir": geo.bearing(lat, lon, q["lat"], q["lon"]), "mmi_est": round(m, 1),
                        "mmi_sigma": round(s, 2)})
    return sorted(out, key=lambda r: (-r["mmi_est"], r["dist_km"]))


# ------------------------------------------------------------------ hot zones (DBSCAN)
@dataclass
class Zone:
    label: int
    count: int
    max_mag: float
    lat: float
    lon: float
    name: str
    energy_share: float
    ids: list[str] = field(default_factory=list)


def hot_zones(quakes: list[dict], eps_km: float = 150.0, min_samples: int = 5) -> tuple[list[int], list[Zone]]:
    """DBSCAN with the haversine metric. Returns a label for every quake (-1 = scattered) and the zones, biggest first."""
    if len(quakes) < min_samples:
        return [-1] * len(quakes), []
    from sklearn.cluster import DBSCAN

    xy = np.radians([[q["lat"], q["lon"]] for q in quakes])
    labels = DBSCAN(eps=eps_km / geo.EARTH_KM, min_samples=min_samples, metric="haversine", algorithm="ball_tree").fit_predict(xy)
    total = sum(energy_j(q["mag"]) for q in quakes) or 1.0
    zones = []
    for lab in sorted(set(labels) - {-1}):
        members = [q for q, lb in zip(quakes, labels, strict=True) if lb == lab]
        big = max(members, key=lambda q: q["mag"])
        # centre: mean of unit vectors (correct across the date line)
        v = np.array([[math.cos(math.radians(q["lat"])) * math.cos(math.radians(q["lon"])),
                       math.cos(math.radians(q["lat"])) * math.sin(math.radians(q["lon"])),
                       math.sin(math.radians(q["lat"]))] for q in members]).mean(axis=0)
        lat, lon = math.degrees(math.atan2(v[2], math.hypot(v[0], v[1]))), math.degrees(math.atan2(v[1], v[0]))
        zones.append(Zone(int(lab), len(members), big["mag"], round(lat, 2), round(lon, 2), short_place(big["place"]),
                          round(sum(energy_j(q["mag"]) for q in members) / total, 3), [q["id"] for q in members]))
    zones.sort(key=lambda z: (-z.count, -z.max_mag))
    return [int(x) for x in labels], zones


def short_place(place: str) -> str:
    """'12 km NE of Uttarkashi, India' -> 'Uttarkashi, India'."""
    if " of " in place:
        place = place.split(" of ", 1)[1]
    return place.strip() or "Unnamed area"


# ------------------------------------------------------------------ unusual quakes (Isolation Forest)
FEATURES = ("mag", "depth", "remote")
REASONS = {
    "mag": ("Much stronger than most quakes in this list (M{v:.1f}; typical M{med:.1f})",
            "इस सूची के ज़्यादातर भूकंपों से बहुत तेज़ (M{v:.1f}; आम तौर पर M{med:.1f})",
            "اس فہرست کے زیادہ تر زلزلوں سے بہت تیز (M{v:.1f}؛ عام طور پر M{med:.1f})"),
    "mag_low": ("Weaker than usual for where it happened (M{v:.1f}; typical M{med:.1f})",
                "अपनी जगह के हिसाब से कमज़ोर (M{v:.1f}; आम तौर पर M{med:.1f})",
                "اپنی جگہ کے حساب سے کمزور (M{v:.1f}؛ عام طور پر M{med:.1f})"),
    "depth": ("Very deep: {v:.0f} km down (most are about {med:.0f} km)", "बहुत गहरा: {v:.0f} किमी नीचे (ज़्यादातर लगभग {med:.0f} किमी)",
              "بہت گہرا: {v:.0f} کلومیٹر نیچے (زیادہ تر تقریباً {med:.0f} کلومیٹر)"),
    "depth_low": ("Very shallow: {v:.0f} km down, so shaking is stronger above it", "बहुत उथला: {v:.0f} किमी नीचे, इसलिए ऊपर झटके तेज़",
                  "بہت اتھلا: {v:.0f} کلومیٹر نیچے، اس لیے اوپر جھٹکے تیز"),
    "remote": ("Far from other quakes: the nearest five are {v:.0f} km away on average (usually {med:.0f} km)",
               "दूसरे भूकंपों से दूर: पास के पाँच औसतन {v:.0f} किमी दूर (आम तौर पर {med:.0f} किमी)",
               "دوسرے زلزلوں سے دور: قریب کے پانچ اوسطاً {v:.0f} کلومیٹر دور (عام طور پر {med:.0f} کلومیٹر)"),
    "remote_low": ("In a tight burst of quakes: the nearest five are only {v:.0f} km away", "भूकंपों के घने झुंड में: पास के पाँच सिर्फ़ {v:.0f} किमी दूर",
                   "زلزلوں کے گھنے جھنڈ میں: قریب کے پانچ صرف {v:.0f} کلومیٹر دور"),
}


def _remoteness(quakes: list[dict], k: int = 5) -> np.ndarray:
    from sklearn.neighbors import BallTree

    xy = np.radians([[q["lat"], q["lon"]] for q in quakes])
    kk = min(k + 1, len(quakes))
    d, _ = BallTree(xy, metric="haversine").query(xy, k=kk)
    return d[:, 1:].mean(axis=1) * geo.EARTH_KM


def unusual(quakes: list[dict], share: float = 0.03, lang: str = "en", seed: int = 42) -> list[dict]:
    """The most unusual quakes (about `share` of the list), each with an anomaly score (0-1, higher = stranger)
    and up to two plain reasons. Needs at least 30 quakes."""
    if len(quakes) < 30:
        return []
    from sklearn.ensemble import IsolationForest

    raw = np.column_stack([[q["mag"] for q in quakes], [max(q["depth"], 0.1) for q in quakes], _remoteness(quakes)])
    x = np.column_stack([raw[:, 0], np.log10(raw[:, 1] + 1), np.log10(raw[:, 2] + 1)])
    med = np.median(x, axis=0)
    scale = np.where(x.std(axis=0) > 1e-9, x.std(axis=0), 1.0)
    z = (x - med) / scale
    model = IsolationForest(n_estimators=300, contamination=share, random_state=seed).fit(z)
    flags = model.predict(z)
    score = -model.score_samples(z)
    lo, hi = score.min(), score.max()
    li = {"en": 0, "hi": 1, "ur": 2}.get(lang, 0)
    raw_med = np.median(raw, axis=0)
    out = []
    for i in np.where(flags == -1)[0]:
        contrib = []
        for j in range(3):
            zz = z[i].copy()
            zz[j] = 0.0  # this feature set to the typical value
            contrib.append(score[i] + model.score_samples(zz.reshape(1, -1))[0])  # = drop in strangeness
        reasons = []
        for j in np.argsort(contrib)[::-1][:2]:
            if contrib[j] <= 0.005:
                continue
            key = FEATURES[j] + ("" if z[i, j] >= 0 else "_low")
            reasons.append(REASONS[key][li].format(v=raw[i, j], med=raw_med[j]))
        if not reasons:
            reasons.append(("An unusual mix of strength, depth and place", "ताक़त, गहराई और जगह का असामान्य मेल",
                            "طاقت، گہرائی اور جگہ کا غیر معمولی امتزاج")[li])
        out.append({**quakes[i], "anomaly": round(float((score[i] - lo) / (hi - lo + 1e-12)), 2), "reasons": reasons,
                    "remote_km": round(float(raw[i, 2]))})
    return sorted(out, key=lambda r: -r["anomaly"])


# ------------------------------------------------------------------ Gutenberg-Richter
@dataclass
class GR:
    b: float | None
    sigma: float | None
    a: float | None
    mc: float | None
    n: int
    reliable: bool


def completeness(mags: list[float], dm: float = 0.1) -> float | None:
    """Magnitude of completeness by maximum curvature, +0.2 (Woessner and Wiemer 2005)."""
    if len(mags) < 10:
        return None
    bins = np.round(np.array(mags) / dm) * dm
    vals, counts = np.unique(np.round(bins, 1), return_counts=True)
    return round(float(vals[np.argmax(counts)]) + 0.2, 1)


def b_value(mags: list[float], dm: float = 0.1, mc: float | None = None) -> GR:
    mags = [m for m in mags if m is not None]
    mc = completeness(mags, dm) if mc is None else mc
    if mc is None:
        return GR(None, None, None, None, len(mags), False)
    m = np.array([x for x in mags if x >= mc - 1e-9])
    n = len(m)
    if n < 10 or m.mean() - (mc - dm / 2) <= 0:
        return GR(None, None, None, mc, n, False)
    b = math.log10(math.e) / float(m.mean() - (mc - dm / 2))
    sigma = 2.3 * b ** 2 * math.sqrt(float(((m - m.mean()) ** 2).sum()) / (n * (n - 1)))
    a = math.log10(n) + b * mc
    return GR(round(b, 2), round(sigma, 2), round(a, 2), mc, n, n >= 50)


def gr_points(mags: list[float], dm: float = 0.1) -> list[tuple[float, int]]:
    """(magnitude, number of quakes at or above it) for the Gutenberg-Richter chart."""
    if not mags:
        return []
    lo, hi = math.floor(min(mags) * 10) / 10, max(mags)
    out, m = [], lo
    arr = np.array(mags)
    while m <= hi + 1e-9:
        out.append((round(m, 1), int((arr >= m - 1e-9).sum())))
        m += dm
    return out


def region_stats(quakes: list[dict]) -> dict:
    mags = [q["mag"] for q in quakes]
    gr = b_value(mags)
    big = max(quakes, key=lambda q: q["mag"]) if quakes else None
    return {"count": len(quakes), "m4": sum(m >= 4 for m in mags), "m5": sum(m >= 5 for m in mags), "m6": sum(m >= 6 for m in mags),
            "max_mag": big["mag"] if big else None, "max_place": big["place"] if big else "", "max_time": big["time"] if big else "",
            "energy_j": sum(energy_j(m) for m in mags), "b": gr.b, "b_sigma": gr.sigma, "mc": gr.mc, "b_reliable": gr.reliable,
            "mean_depth": round(float(np.mean([q["depth"] for q in quakes])), 1) if quakes else None}


# ------------------------------------------------------------------ aftershocks (Reasenberg and Jones 1989)
RJ_GENERIC = {"a": -1.67, "b": 0.91, "p": 1.08, "c": 0.05}


def aftershock_zone_km(mag: float) -> float:
    """Search radius: twice the Wells and Coppersmith (1994) surface rupture length, at least 20 km."""
    return max(20.0, 2 * 10 ** (-2.44 + 0.59 * mag))


def _integral(t1: float, t2: float, p: float, c: float) -> float:
    if abs(p - 1.0) < 1e-9:
        return math.log((t2 + c) / (t1 + c))
    return ((t2 + c) ** (1 - p) - (t1 + c) ** (1 - p)) / (1 - p)


def expected(main: float, m: float, t1: float, t2: float, prm: dict) -> float:
    """Expected number of aftershocks of magnitude >= m between t1 and t2 days after the mainshock."""
    return 10 ** (prm["a"] + prm["b"] * (main - m)) * _integral(t1, t2, prm["p"], prm["c"])


def chance(main: float, m: float, t1: float, t2: float, prm: dict) -> float:
    return 1.0 - math.exp(-expected(main, m, t1, t2, prm))


def fit_a(main: float, seen: list[dict], main_time: datetime, now: datetime, mmin: float, prm: dict | None = None) -> tuple[dict, int]:
    """Update the a-value from the aftershocks seen so far (M >= mmin). The generic and observed a-values are blended
    by weight n / (n + 10), so a handful of aftershocks moves it a little and many move it a lot."""
    prm = dict(prm or RJ_GENERIC)
    t = max((now - main_time).total_seconds() / 86400, 1e-3)
    n = sum(1 for q in seen if q["mag"] >= mmin)
    if n == 0 or t < 0.05:
        return prm, n
    a_obs = math.log10(n / _integral(0.0, t, prm["p"], prm["c"])) - prm["b"] * (main - mmin)
    w = n / (n + 10.0)
    prm["a"] = round((1 - w) * prm["a"] + w * a_obs, 3)
    return prm, n


def aftershock_forecast(main_q: dict, quakes: list[dict], now: datetime | None = None) -> dict:
    """Chance of aftershocks of M3+, M5+ and as big as the mainshock in the next day, week and month."""
    now = now or datetime.now(UTC)
    mt = parse_time(main_q["time"])
    r = aftershock_zone_km(main_q["mag"])
    seen = [q for q in quakes if q["id"] != main_q["id"] and parse_time(q["time"]) > mt
            and geo.km(q["lat"], q["lon"], main_q["lat"], main_q["lon"]) <= r]
    mmin = max(2.5, min((q["mag"] for q in seen), default=3.0))
    mmin = max(mmin, 3.0) if len(seen) > 5 else mmin
    prm, n = fit_a(main_q["mag"], seen, mt, now, mmin)
    t0 = max((now - mt).total_seconds() / 86400, 0.0)
    windows = {"day": 1, "week": 7, "month": 30}
    rows = []
    for m in sorted({3.0, 5.0, round(main_q["mag"], 1)}):
        if m > main_q["mag"] + 0.01:
            continue
        rows.append({"mag": m, **{k: round(chance(main_q["mag"], m, t0, t0 + d, prm), 3) for k, d in windows.items()},
                     **{f"n_{k}": round(expected(main_q["mag"], m, t0, t0 + d, prm), 1) for k, d in windows.items()}})
    return {"zone_km": round(r), "seen": len(seen), "used": n, "mmin": mmin, "params": prm, "days_since": round(t0, 2),
            "rows": rows, "aftershocks": sorted(seen, key=lambda q: q["time"])}


# ------------------------------------------------------------------ tsunami
SEA_WORDS = ("sea", "ocean", "coast", "off ", "islands", "island", "ridge", "trench", "bay", "gulf", "strait", "andaman", "nicobar")


def tsunami_risk(q: dict) -> str:
    """'flag' when USGS marks the quake as in an ocean region and large enough to check (not a warning), 'possible' for a
    large shallow quake that looks undersea, else 'none'. Only INCOIS and national warning centres issue warnings."""
    if q.get("tsunami"):
        return "flag"
    undersea = any(w in (q.get("place") or "").lower() for w in SEA_WORDS)
    if undersea and q["mag"] >= 6.5 and q["depth"] <= 100:
        return "possible"
    return "none"


def age_hours(q: dict, now: datetime | None = None) -> float:
    now = now or datetime.now(UTC)
    return (now - parse_time(q["time"])).total_seconds() / 3600
