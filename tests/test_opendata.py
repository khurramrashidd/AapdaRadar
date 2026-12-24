"""The commercial-use data sources: MET Norway, NASA POWER, NASA GEOS-CF, GEOGLOWS and GeoNames. Offline: every answer is faked
in the format the real services use."""

from __future__ import annotations

import json
import struct
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from aapdaradar import opendata as od

UTC = timezone.utc
NOW = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
AGENT = "Test/1.0 (test@example.com)"


def met_answer() -> dict:
    series, t = [], NOW
    while t < NOW + timedelta(days=9):
        hourly = t < (NOW + timedelta(hours=60)).replace(hour=0)
        ist = t + timedelta(hours=5.5)
        temp = 25.0 + (8 if 11 <= ist.hour <= 16 else 0)
        d = {"instant": {"details": {"air_temperature": temp, "relative_humidity": 50.0, "wind_speed": 10.0, "wind_from_direction": 270.0,
                                     "air_pressure_at_sea_level": 1010.0, "cloud_area_fraction": 20.0, "dew_point_temperature": 14.0,
                                     "ultraviolet_index_clear_sky": 7.0 if temp > 30 else 0.0}},
             "next_6_hours": {"summary": {"symbol_code": "rainshowers_day"}, "details": {
                 "air_temperature_max": 36.0 if t.hour == 6 else temp + 1, "air_temperature_min": 19.0 if t.hour == 18 else temp - 1,
                 "precipitation_amount": 6.0}}}
        if hourly:
            d["next_1_hours"] = {"summary": {"symbol_code": "partlycloudy_day"}, "details": {"precipitation_amount": 1.0}}
        series.append({"time": t.strftime("%Y-%m-%dT%H:%M:%SZ"), "data": d})
        t += timedelta(hours=1) if hourly else timedelta(hours=6 - t.hour % 6)
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [73.03, 19.03, 18]}, "properties": {"timeseries": series}}


def geos_das(start: datetime) -> str:
    return ('Attributes {\n time {\n String grads_dim "t";\n String grads_size "120";\n '
            f'String grads_min "{start.strftime("%H:%Mz%d%b%Y").lower()}";\n String grads_step "60mn";\n }}\n}}')


def handler(seen: list, binary: bool = True):
    start = (NOW - timedelta(hours=30)).replace(minute=30)

    def run(r: httpx.Request) -> httpx.Response:
        seen.append(r)
        host, path = r.url.host, r.url.path
        assert r.headers["user-agent"] == AGENT
        if host == "api.met.no":
            return httpx.Response(200, json=met_answer())
        if host == "power.larc.nasa.gov":
            q = r.url.params
            a, b = (datetime.strptime(q[k], "%Y%m%d") for k in ("start", "end"))
            names = q["parameters"].split(",")
            if "/daily/" in path:
                keys = [(a + timedelta(days=i)).strftime("%Y%m%d") for i in range((b - a).days + 1)]
            else:
                assert q["time-standard"] == "UTC"
                keys = [(a + timedelta(hours=i)).strftime("%Y%m%d%H") for i in range(24 * ((b - a).days + 1))]
            vals = {n: {k: (100.0 if n == "PS" else 5.0 if n == "WS10M" else 30.0) for k in keys} for n in names}
            vals[names[0]][keys[-1]] = -999.0
            return httpx.Response(200, json={"properties": {"parameter": vals}})
        if host == "opendap.nccs.nasa.gov":
            if path.endswith(".das"):
                return httpx.Response(200, text=geos_das(start))
            var = r.url.query.decode().split("[")[0].split(".")[0]
            assert "[436" in r.url.query.decode() and "[1012" in r.url.query.decode()
            v = [40.0 if var.startswith("pm") else 2e-8] * 119 + [1e15]
            if path.endswith(".dods"):
                if not binary:
                    return httpx.Response(200, text="<html>GrADS Data Server - error</html>")
                return httpx.Response(200, content=b"Dataset {\n Float32 x[time = 120];\n} aqc;\nData:\n" + struct.pack(">II120f", 120, 120, *v))
            body = f"{var}, [120][1][1][1]\n" + "\n".join(f"[{i}][0][0], {x}" for i, x in enumerate(v)) + "\n\ntime, [120]\n1.0, 2.0\n"
            return httpx.Response(200, text=body)
        if host == "geoglows.ecmwf.int":
            if path.endswith("getriverid"):
                return httpx.Response(200, json={"river_id": 441112313})
            if "forecaststats" in path:
                times = [(NOW + timedelta(hours=3 * i)).isoformat() for i in range(120)]
                return httpx.Response(200, json={"datetime": times, "flow_med": ["" if i == 0 else 100 + i for i in range(120)], "metadata": {}})
            days = [f"2020-01-{i:02d}T00:00:00+00:00" for i in range(1, 31)]
            return httpx.Response(200, json={"datetime": days, "441112313": list(range(30))})
        if host == "nominatim.openstreetmap.org":
            assert r.url.params["countrycodes"] == "in"
            return httpx.Response(200, json=[{"name": "Tiny Village", "lat": "20.5", "lon": "75.5", "display_name": "Tiny Village, India",
                                              "address": {"state": "Maharashtra", "country_code": "in", "county": "Jalgaon"}}])
        if host.startswith("customer-"):
            assert r.url.params["apikey"] == "paid"
            return httpx.Response(200, json={"daily": {"time": ["x"]}})
        raise AssertionError(f"unexpected address {r.url}")
    return httpx.MockTransport(run)


def test_forecast_days_and_hours():
    d = od.forecast(19.03, 73.03, {"daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,wind_gusts_10m_max,weather_code,"
                                            "precipitation_probability_max,relative_humidity_2m_min", "forecast_days": 7,
                                   "current": "temperature_2m,wind_speed_10m"}, AGENT, handler([]))
    assert d["elevation"] == 18 and len(d["daily"]["time"]) == 7
    day = d["daily"]
    assert day["temperature_2m_max"][2] == 36.0 and day["temperature_2m_min"][2] == 19.0  # from the 6-hour max and min
    assert day["precipitation_sum"][1] == pytest.approx(24, abs=1) and day["precipitation_sum"][4] == 24.0
    assert day["wind_gusts_10m_max"][1] == 54.0 and day["precipitation_probability_max"][1] is None
    assert d["current"]["wind_speed_10m"] == 36.0
    h = od.forecast(19.03, 73.03, {"hourly": "temperature_2m,precipitation,wind_speed_10m,shortwave_radiation", "forecast_days": 4,
                                   "past_days": 3, "wind_speed_unit": "kmh"}, AGENT, handler([]))["hourly"]
    assert len({len(v) for v in h.values()}) == 1 and h["time"] == sorted(set(h["time"]))
    assert h["time"][0] < (NOW - timedelta(days=2)).strftime("%Y-%m-%d") and h["precipitation"][-1] == 1.0
    assert h["shortwave_radiation"][-1] is None and h["shortwave_radiation"][0] is not None  # sunshine only in the past part


def test_past_weather():
    a = od.archive(19.0, 73.0, {"daily": "temperature_2m_max,temperature_2m_min", "start_date": "2024-01-01", "end_date": "2024-01-10"}, AGENT, handler([]))
    assert a["daily"]["time"][0] == "2024-01-01" and a["daily"]["temperature_2m_max"][-1] is None and a["daily"]["temperature_2m_min"][0] == 30.0
    h = od.archive(19.0, 73.0, {"hourly": "temperature_2m,surface_pressure,wind_speed_10m,apparent_temperature", "start_date": "2024-01-01",
                                "end_date": "2024-01-02"}, AGENT, handler([]))["hourly"]
    assert h["time"][0] == "2024-01-01T00:00" and h["surface_pressure"][0] == 1000.0 and h["wind_speed_10m"][0] == 18.0
    assert h["apparent_temperature"][0] is not None


@pytest.mark.parametrize("binary", [True, False])
def test_air_quality(binary):
    h = od.air(19.0, 73.0, {"hourly": "pm2_5,pm10,ozone,dust", "past_days": 1, "forecast_days": 4}, AGENT, handler([], binary))["hourly"]
    assert 60 <= len(h["time"]) <= 121 and h["pm2_5"][0] == 40.0 and h["dust"][0] is None
    assert h["ozone"][0] == pytest.approx(20 * 47.998 / 24.45, abs=0.1)
    now = datetime.now(UTC).astimezone(od.IST).strftime("%Y-%m-%dT%H:00")
    assert now in h["time"]
    assert od.air(19.0, 73.0, {"hourly": "pm2_5", "start_date": "2024-01-01", "end_date": "2024-02-01"}, AGENT, handler([]))["hourly"]["time"] == []


def test_grads_time_and_bad_answers():
    assert od._grads_time("09:30z07oct2026") == datetime(2026, 10, 7, 9, 30, tzinfo=UTC)
    with pytest.raises(od.SourceError):
        od.parse_ascii("<html>error</html>", "pm25_rh35")
    with pytest.raises(od.SourceError):
        od.parse_dods(b"<html>error</html>")
    with pytest.raises(httpx.HTTPError):  # the apps already catch httpx errors
        od.forecast(19, 73, {"daily": "temperature_2m_max"}, AGENT, httpx.MockTransport(lambda r: httpx.Response(403)))


def test_rivers():
    now = od.river(25.6, 85.1, {}, AGENT, handler([]))["daily"]
    assert 14 <= len(now["time"]) <= 16 and all(v > 100 for v in now["river_discharge"])
    past = od.river(25.6, 85.1, {"start_date": "2020-01-05", "end_date": "2020-01-10"}, AGENT, handler([]))["daily"]
    assert past["time"][0] == "2020-01-05" and past["river_discharge"] == [4.0, 5.0, 6.0, 7.0, 8.0, 9.0]


def test_places_need_no_network_for_towns():
    seen: list = []
    t = handler(seen)
    for name, state in (("Panvel", "Maharashtra"), ("panvel", "Maharashtra"), ("पनवेल", "Maharashtra"), ("Dhaka", "Bihar"), ("Bombay", "Maharashtra")):
        hit = od.find_places(name, 5, True, AGENT, t)[0]
        assert hit["admin1"] == state and hit["country_code"] == "IN", name
    assert not seen
    assert od.find_places("Aurangabad, Bihar", 3, True, AGENT, t)[0]["admin1"] == "Bihar"
    assert od.find_places("P", 5, True, AGENT, t) == []


def test_small_places_use_openstreetmap_once():
    seen: list = []
    hit = od.find_places("Tiny Village Xyz", 5, True, AGENT, handler(seen))
    assert hit[0]["name"] == "Tiny Village" and hit[0]["admin2"] == "Jalgaon" and len(seen) == 1
    assert od.find_places("Tiny Village Xyz", 5, True, AGENT, handler(seen), nominatim=False) == [] and len(seen) == 1


def test_free_open_meteo_is_never_called_and_paid_key_is_used():
    seen: list = []
    t = handler(seen)
    for host, params in (("api", {"latitude": 19, "longitude": 73, "daily": "temperature_2m_max"}),
                         ("archive-api", {"latitude": 19, "longitude": 73, "daily": "temperature_2m_max", "start_date": "2024-01-01", "end_date": "2024-01-03"}),
                         ("air-quality-api", {"latitude": 19, "longitude": 73, "hourly": "pm2_5"}),
                         ("flood-api", {"latitude": 19, "longitude": 73}), ("geocoding-api", {"name": "Panvel", "countryCode": "IN"})):
        json.dumps(od.get_json(f"https://{host}.open-meteo.com/v1/x", params, agent=AGENT, transport=t))
    assert seen and not any("open-meteo" in r.url.host for r in seen)
    od.get_json("https://api.open-meteo.com/v1/forecast", {"latitude": 1, "longitude": 1}, agent=AGENT, key="paid", transport=t)
    assert seen[-1].url.host == "customer-api.open-meteo.com"
