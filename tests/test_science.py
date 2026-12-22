from datetime import UTC, date, datetime, timedelta

import numpy as np

from aapdaradar import geo, hazards, seismo
from tests.conftest import quake


def test_geo_locate_and_zones():
    assert geo.locate(18.99, 73.11).district == "Raigad"
    assert geo.locate(28.61, 77.21).state == "Delhi"
    assert geo.locate(35.5, 77.8).state == "Ladakh"  # official outline
    assert not geo.locate(30.15, 89.85).in_india and not geo.locate(51.5, 0).in_india
    assert len(geo.states()) == 36 and geo.districts("Kerala")
    assert 1130 < geo.km(28.61, 77.21, 19.08, 72.88) < 1170
    assert geo.bearing(19.0, 73.0, 28.6, 77.2) == "N" or geo.bearing(19.0, 73.0, 28.6, 77.2) == "NE"
    assert geo.zone_at(19.08, 72.88)["zone"] == "III" and geo.zone_at(26.14, 91.74)["zone"] == "V" and geo.zone_at(12.97, 77.59)["zone"] == "II"
    assert geo.zone_at(28.61, 77.21)["zone"] == "IV"
    z = geo.zones()
    assert z["code"] == "IS 1893 (Part 1): 2016" and "withdrawn" in z["note"]["en"] and len(z["towns"]) > 100


def test_shaking_and_energy():
    assert seismo.mmi_at(7.0, 15, 10)[0] > seismo.mmi_at(7.0, 150, 10)[0] > seismo.mmi_at(7.0, 600, 10)[0]
    assert 7 <= seismo.mmi_at(7.0, 15, 10)[0] <= 8.5
    assert seismo.felt_radius_km(7.0) > seismo.felt_radius_km(5.0) > seismo.felt_radius_km(3.5)
    assert round(seismo.times_stronger(7, 6)) == 32
    assert "megatons" in seismo.energy_text(seismo.energy_j(8.0))
    assert seismo.mmi_label(5.4, "hi").startswith("V ")
    q = [quake("a", lat=28.5, lon=84.5, mag=6.5), quake("b", lat=10, lon=10, mag=3.0)]
    s = seismo.shaking_at(27.7, 85.3, q)
    assert [x["id"] for x in s] == ["a"] and s[0]["mmi_est"] > 4


def _cluster(n, lat, lon, sd, rng, mag=3.5, depth=10.0, prefix="c"):
    return [quake(f"{prefix}{i}", lat=float(lat + rng.normal(0, sd)), lon=float(lon + rng.normal(0, sd)), mag=float(mag + rng.exponential(0.4)),
                  depth=float(depth + abs(rng.normal(0, 3)))) for i in range(n)]


def test_hot_zones_and_unusual():
    rng = np.random.default_rng(1)
    rows = _cluster(40, 28.3, 84.6, 0.3, rng, prefix="n") + _cluster(40, 12.0, 93.0, 0.3, rng, prefix="a") + [quake("deep", lat=28.5, lon=84.4, depth=600, mag=6.8)]
    labels, zones = seismo.hot_zones(rows, 150, 5)
    assert len(zones) == 2 and len(labels) == len(rows) and zones[0].count >= 40
    odd = seismo.unusual(rows, 0.03)
    assert odd and odd[0]["id"] == "deep" and any("deep" in r.lower() or "stronger" in r.lower() for r in odd[0]["reasons"])
    assert seismo.unusual(rows[:10]) == []
    hi = seismo.unusual(rows, 0.03, lang="hi")
    assert any(any("\u0900" <= ch <= "\u097f" for ch in r) for r in hi[0]["reasons"])


def test_b_value_recovers_known_slope():
    rng = np.random.default_rng(3)
    mags = list(np.round(3.0 + rng.exponential(1 / (1.0 * np.log(10)), 3000), 1))
    gr = seismo.b_value(mags)
    assert gr.reliable and 0.9 < gr.b < 1.1 and gr.mc <= 3.4
    assert seismo.b_value([3.0, 3.1]).b is None
    assert seismo.gr_points([3.0, 3.5, 4.0])[0] == (3.0, 3)


def test_aftershocks():
    now = datetime(2026, 12, 22, tzinfo=UTC)
    main = quake("m", (now - timedelta(days=2)).isoformat(), mag=6.5)
    p = seismo.RJ_GENERIC
    assert seismo.chance(6.5, 5.0, 0, 7, p) > seismo.chance(6.5, 5.0, 7, 14, p)  # rate decays
    assert seismo.chance(6.5, 3.0, 0, 7, p) > seismo.chance(6.5, 6.0, 0, 7, p)
    after = [quake(f"a{i}", (now - timedelta(days=2) + timedelta(minutes=10 + 12 * i)).isoformat(), lat=28.42, lon=84.41, mag=3.5) for i in range(200)]
    fc_busy = seismo.aftershock_forecast(main, [main] + after, now)
    fc_quiet = seismo.aftershock_forecast(main, [main], now)
    assert fc_busy["seen"] == 200 and fc_busy["params"]["a"] > fc_quiet["params"]["a"]
    assert all(0 <= r["week"] <= 1 for r in fc_busy["rows"]) and fc_busy["zone_km"] >= 20


def test_tsunami_flag():
    assert seismo.tsunami_risk(quake(mag=7.2, place="off the coast of Sumatra", depth=20)) == "possible"
    assert seismo.tsunami_risk(quake(mag=7.2, place="Gorkha, Nepal")) == "none"
    assert seismo.tsunami_risk(quake(mag=6.0, tsunami=1)) == "flag"


def test_heat_cold_aqi_river():
    assert hazards.heat_level(46, None) == "heatwave" and hazards.heat_level(47.5, 40) == "severe"
    assert hazards.heat_level(41, 35.5) == "heatwave" and hazards.heat_level(41, 40) == "hot" and hazards.heat_level(38, 30) == "none"
    assert hazards.heat_level(32, 26, "hills") == "heatwave" and hazards.heat_level(38, 33, "coast") == "heatwave"
    assert hazards.cold_level(3, 10) == "coldwave" and hazards.cold_level(1.5, 8) == "severe" and hazards.cold_level(9, 16) == "severe" and hazards.cold_level(9, 15) == "coldwave"
    assert hazards.cold_level(15, 14) == "none"
    assert hazards.sub_index(30, hazards.PM25) == 50 and hazards.sub_index(60, hazards.PM25) == 100 and hazards.sub_index(250, hazards.PM25) == 400
    assert hazards.sub_index(100, hazards.PM10) == 100 and hazards.aqi_band(350) == "very_poor"
    hours = [f"2026-12-{d:02d}T{h:02d}:00" for d in (22, 23) for h in range(24)]
    a = hazards.aqi({"hourly": {"time": hours, "pm2_5": [150.0] * 48, "pm10": [200.0] * 48}})
    assert a["days"][0]["band"] == "very_poor" and a["days"][0]["main"] == "PM2.5"
    assert hazards.rain_level(120) == "very_heavy" and hazards.wind_level(130) == "cyclonic"
    past_t = [(date(2016, 1, 1) + timedelta(days=i)).isoformat() for i in range(3650)]
    past = {"daily": {"time": past_t, "river_discharge": [100.0 + (i % 365 == 200) * 50 for i in range(3650)]}}
    days = [(date(2026, 12, 15) + timedelta(days=i)).isoformat() for i in range(37)]
    now = {"daily": {"time": days, "river_discharge": [100.0] * 20 + [900.0] + [100.0] * 16}}
    r = hazards.river_outlook({"now": now, "past": past}, today=date(2026, 12, 22))
    assert r["level"] == "extreme" and r["peak"]["q"] == 900
    assert hazards.river_outlook({"now": {"daily": {}}, "past": {}})["level"] == "none"
    norm = hazards.normal_for(["2026-06-01"], {"daily": {"time": past_t, "temperature_2m_max": [40.0] * 3650}})
    assert norm == [40.0]
    fc = {"elevation": 1500, "daily": {"time": ["2026-06-01"], "temperature_2m_max": [31.0], "temperature_2m_min": [20.0], "precipitation_sum": [70],
                                       "wind_gusts_10m_max": [80]}}
    d = hazards.heat_days(fc, {"daily": {"time": past_t, "temperature_2m_max": [25.0] * 3650}})
    assert d[0]["heat"] == "heatwave"  # hills: 30 C start, 6 C above normal
    risks = hazards.place_risks(d, {"days": []}, {"level": "high"})
    assert ("heat", "heatwave") in risks and ("rain", "heavy") in risks and ("wind", "gale") in risks and ("river", "high") in risks
