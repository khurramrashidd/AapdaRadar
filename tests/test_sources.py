import json

import httpx
import pytest

from aapdaradar import sources
from tests.conftest import quake

USGS = {"type": "FeatureCollection", "features": [
    {"id": "us7000abcd", "geometry": {"type": "Point", "coordinates": [84.4, 28.45, 12.0]},
     "properties": {"mag": 6.4, "place": "18 km NW of Gorkha, Nepal", "time": 1766395800000, "url": "https://earthquake.usgs.gov/x", "felt": 1650,
                    "cdi": 6.1, "mmi": 7.2, "alert": "yellow", "tsunami": 0, "sig": 800, "magType": "mww", "type": "earthquake", "status": "reviewed"}},
    {"id": "us7000qb", "geometry": {"type": "Point", "coordinates": [-120.0, 36.0, 3.0]},
     "properties": {"mag": 2.6, "place": "quarry", "time": 1766395800000, "type": "quarry blast"}},
    {"id": "nomag", "geometry": {"type": "Point", "coordinates": [1, 1, 1]}, "properties": {"mag": None, "time": 1766395800000}}]}
EMSC = {"type": "FeatureCollection", "features": [
    {"id": "20261222_0000045", "properties": {"lat": 28.47, "lon": 84.38, "depth": 10, "mag": 6.3, "magtype": "mw", "time": "2026-12-22T09:30:15.2Z",
                                             "flynn_region": "NEPAL", "unid": "20261222_0000045", "auth": "EMSC", "evtype": "ke"}},
    {"id": "x2", "properties": {"lat": 23.5, "lon": 70.3, "depth": 15, "mag": 3.1, "magtype": "ml", "time": "2026-12-22T01:02:03Z",
                                "flynn_region": "GUJARAT, INDIA", "unid": "x2", "auth": "NCS", "evtype": "ke"}},
    {"id": "x3", "properties": {"lat": 1, "lon": 1, "depth": 1, "mag": 3.0, "time": "2026-12-22T01:02:03Z", "unid": "x3", "evtype": "qb"}}]}
NCS = """<html><body><table><tr><th>Magnitude</th><th>Origin Time</th><th>Lat</th><th>Long</th><th>Depth</th><th>Region</th><th>Location</th><th>Type</th><th>Did You Felt Quake</th></tr>
<tr><td>4.0</td><td>2026-12-22 07:20:21</td><td>12.926</td><td>75.550</td><td>5 km</td><td>Dakshina Kannada, Karnataka</td><td>75km E of Mangalore, Karnataka, India</td><td>Reviewed</td><td><a>Felt it</a></td></tr>
<tr><td>4.1</td><td>2026-12-22 05:43:26</td><td>31.587</td><td>93.658</td><td>230</td><td>Tibet</td><td>413km NNW of Basar, Arunachal Pradesh, India</td><td>Reviewed</td><td></td></tr>
<tr><td>bad</td><td>row</td><td></td><td></td><td></td><td></td></tr></table></body></html>"""
GDACS = {"type": "FeatureCollection", "features": [
    {"type": "Feature", "geometry": {"type": "Point", "coordinates": [86.8, 14.5]},
     "properties": {"eventtype": "TC", "eventid": 1001, "name": "Tropical Cyclone DANA-26", "alertlevel": "Orange", "country": "India",
                    "fromdate": "2026-12-20T00:00:00", "todate": "2026-12-23T00:00:00", "iscurrent": "true",
                    "severitydata": {"severity": 120, "severitytext": "Category 1, 120 km/h", "severityunit": "km/h"},
                    "url": {"report": "https://www.gdacs.org/report.aspx?eventid=1001&eventtype=TC"}}},
    {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]}, "properties": {"eventtype": "FL"}}]}
EONET = {"events": [{"id": "EONET_1", "title": "Wildfire in Uttarakhand", "closed": None, "categories": [{"id": "wildfires"}],
                     "sources": [{"url": "https://inciweb/x"}],
                     "geometry": [{"date": "2026-12-19T00:00:00Z", "type": "Point", "coordinates": [79.3, 30.1]},
                                  {"date": "2026-12-21T00:00:00Z", "type": "Point", "coordinates": [79.4, 30.2], "magnitudeValue": 1200, "magnitudeUnit": "acres"}]},
                    {"id": "EONET_2", "title": "Polygon only", "categories": [{"id": "seaLakeIce"}], "geometry": [{"type": "Polygon", "coordinates": []}]}]}
SACHET = """<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>All India: CAP Disaster Alert Feeds</title>
<item><title>Dense fog likely in Punjab and Haryana during next 3 hours (Orange)</title><link>FetchXMLFile?identifier=1797878594426009</link>
<pubDate>Mon, 21 Dec 2026 18:46:24 GMT</pubDate><author>IMD</author></item>
<item><title>अगले 3 घंटों में घना कोहरा</title><link>FetchXMLFile?identifier=1797868133107009</link><pubDate>Mon, 21 Dec 2026 15:50:35 GMT</pubDate></item>
<item><title>Cold wave warning for Rajasthan</title><link>https://sachet.ndma.gov.in/cap_public_website/FetchXMLFile?identifier=42</link><pubDate>bad date</pubDate></item>
</channel></rss>"""


def transport(routes: dict):
    def handler(req: httpx.Request):
        for key, (status, body) in routes.items():
            if key in str(req.url):
                if isinstance(body, str):
                    return httpx.Response(status, text=body)
                return httpx.Response(status, json=body)
        return httpx.Response(404, json={})
    return httpx.MockTransport(handler)


@pytest.fixture
def online(monkeypatch):
    monkeypatch.setenv("AAPDARADAR_NET_OFFLINE", "0")


def test_parsers():
    u = sources.usgs_parse(USGS)
    assert len(u) == 1 and u[0]["id"] == "us:us7000abcd" and u[0]["mag"] == 6.4 and u[0]["felt"] == 1650 and u[0]["time"] == "2025-12-22T09:30:00+00:00"
    e = sources.emsc_parse(EMSC)
    assert [x["place"] for x in e] == ["Nepal", "Gujarat, India"]
    n = sources.ncs_parse(NCS)
    assert len(n) == 2 and n[0]["mag"] == 4.0 and n[0]["depth"] == 5 and n[0]["time"] == "2026-12-22T01:50:21+00:00"  # IST to UTC
    assert n[1]["depth"] == 230
    g = sources.gdacs_parse(GDACS)
    assert len(g) == 1 and g[0]["kind"] == "cyclone" and g[0]["level"] == "orange" and g[0]["current"]
    eo = sources.eonet_parse(EONET)
    assert len(eo) == 1 and eo[0]["kind"] == "wildfire" and eo[0]["lat"] == 30.2 and "1200" in eo[0]["severity"]
    sa = sources.sachet_parse(SACHET)
    assert len(sa) == 3 and sa[0]["kind"] == "fog" and sa[0]["level"] == "orange" and set(sa[0]["states"]) == {"Punjab", "Haryana"}
    assert sa[0]["url"].startswith("https://sachet.ndma.gov.in/cap_public_website/FetchXMLFile")
    assert sa[1]["kind"] == "fog" and sa[2]["kind"] == "cold" and sa[2]["start"] == ""


def test_ncs_without_header_uses_default_order():
    page = "<table><tr><td>3.5</td><td>2026-12-22 10:00:00 IST</td><td>30.1</td><td>78.2</td><td>10</td><td>Uttarakhand</td><td>12km N of Uttarkashi</td><td>Reviewed</td></tr></table>"
    rows = sources.ncs_parse(page)
    assert rows and rows[0]["place"] == "12km N of Uttarkashi" and rows[0]["time"] == "2026-12-22T04:30:00+00:00"


def test_merge_removes_duplicates_and_keeps_usgs():
    a = quake("us:1", "2026-12-22T09:30:00+00:00", 28.45, 84.4, 12, 6.4, "Gorkha", "usgs", felt=10)
    b = quake("em:1", "2026-12-22T09:30:15+00:00", 28.47, 84.38, 10, 6.3, "Nepal", "emsc")
    c = quake("ncs:1", "2026-12-22T09:30:20+00:00", 28.5, 84.3, 10, 6.1, "Nepal", "ncs")
    d = quake("em:2", "2026-12-22T09:31:30+00:00", 28.45, 84.4, 10, 4.0, "aftershock", "emsc")
    rows = sources.merge_quakes([b], [c], [a, d])
    assert len(rows) == 2
    top = next(r for r in rows if r["mag"] > 6)
    assert top["source"] == "usgs" and top["felt"] == 10 and set(top["sources"]) == {"usgs", "emsc", "ncs"}


def test_recent_quakes_online_and_fallback(online):
    tr = transport({"summary/4.5_month": (200, USGS), "fdsnws/event/1/query?format=geojson": (200, USGS), "seismicportal": (200, EMSC),
                    "riseq": (200, NCS)})
    f = sources.recent_quakes(30, transport=tr)
    assert f["ok"] and f["source"] == "usgs+emsc+ncs"
    sources.clear_cache()
    down = transport({})
    f2 = sources.recent_quakes(30, transport=down)
    assert not f2["ok"] and f2["source"] in ("sample", "snapshot") and f2.items


def test_cache_serves_stale_copy(online):
    calls = {"n": 0}

    def fn():
        calls["n"] += 1
        if calls["n"] > 1:
            raise RuntimeError("down")
        return sources._fetch([1], "usgs")
    a = sources.cached("k", 0, fn, "usgs")
    b = sources.cached("k", 0, fn, "usgs")
    assert a.items == [1] and b["stale"] and "down" in b["error"]
    assert sources.health()["usgs"]["fail"] >= 1


def test_events_and_sachet_online(online):
    tr = transport({"gdacs": (200, GDACS), "eonet": (200, EONET), "sachet": (200, SACHET)})
    ev = sources.all_events(30, transport=tr)
    assert {e["source"] for e in ev.items} == {"gdacs", "eonet"} and ev["ok"]
    assert len(sources.sachet(transport=tr).items) == 3


def test_offline_events_come_from_snapshot():
    assert sources.gdacs()["source"] in ("sample", "snapshot")
    assert sources.sachet()["stale"]


def test_open_meteo_clients(online, monkeypatch):
    geo = {"results": [{"name": "Panvel", "latitude": 18.99, "longitude": 73.11, "country_code": "IN", "admin1": "Maharashtra", "admin2": "Raigad"}]}
    fc = {"elevation": 20, "daily": {"time": ["2026-12-22"], "temperature_2m_max": [31.0]}}
    tr = transport({"geocoding-api": (200, geo), "api.open-meteo.com/v1/forecast": (200, fc), "archive-api": (200, {"daily": {}}),
                    "air-quality-api": (200, {"hourly": {}}), "flood-api": (200, {"daily": {}})})
    monkeypatch.setenv("OPEN_METEO_API_KEY", "paid")  # the paid plan; the free sources are tested in test_opendata.py
    hits = sources.geocode("Panvel", transport=tr)
    assert hits[0]["admin2"] == "Raigad" and sources.geocode("P", transport=tr) == []
    assert sources.forecast(18.99, 73.11, transport=tr)["elevation"] == 20
    assert "now" in sources.river(18.99, 73.11, transport=tr)
    assert sources.normals(18.99, 73.11, transport=tr) == {"daily": {}}
    assert sources.air(18.99, 73.11, transport=tr) == {"hourly": {}}


def test_offline_blocks_network():
    with pytest.raises(sources.ServiceError):
        sources.geocode("Panvel")


def test_json_roundtrip_of_records():
    q = quake()
    assert json.loads(json.dumps(q))["sources"] == ["usgs"]
