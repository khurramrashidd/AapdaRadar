import asyncio
import json

from mcp import Client

from aapdaradar.mcp_server import build_server

EXPECTED = {"latest_quakes", "quakes_near", "seismic_zone", "aftershock_chance", "unusual_quakes", "hot_zones", "disaster_alerts",
            "place_risks", "region_trends", "safety_guide", "helplines", "past_disasters"}


def run(calls):
    async def go():
        async with Client(build_server(log_level="ERROR")) as c:
            names = {t.name for t in (await c.list_tools()).tools}
            out = []
            for name, args in calls:
                r = await c.call_tool(name, args)
                out.append((r.is_error, r.content[0].text if r.content else ""))
            res = [str(r.uri) for r in (await c.list_resources()).resources]
            prompts = [p.name for p in (await c.list_prompts()).prompts]
            return names, out, res, prompts

    return asyncio.run(go())


def test_mcp_tools_offline():
    names, out, res, prompts = run([
        ("latest_quakes", {"days": 30, "min_mag": 2.5, "region": "south_asia"}),
        ("quakes_near", {"lat": 27.7, "lon": 85.3, "radius_km": 300}),
        ("seismic_zone", {"lat": 26.14, "lon": 91.74}),
        ("hot_zones", {}), ("unusual_quakes", {"lang": "hi"}),
        ("disaster_alerts", {"country": "India"}),
        ("safety_guide", {"hazard": "flood", "lang": "ur"}), ("helplines", {}), ("past_disasters", {"state": "Gujarat"}),
        ("aftershock_chance", {"quake_id": "nope"}), ("seismic_zone", {}),
    ])
    assert EXPECTED == names and "aapdaradar://about" in res and len(prompts) == 2
    ok = [json.loads(t) for e, t in out[:9]]
    assert ok[0]["count"] > 0 and ok[0]["source"] in ("sample", "snapshot")
    assert ok[1]["quakes"] and "est_shaking" in ok[1]["quakes"][0]
    assert ok[2]["zone"] == "V" and ok[2]["state"] == "Assam"
    assert ok[3]["zones"] and ok[4]["quakes"]
    assert ok[5]["events"] and "sachet" in ok[5]
    assert ok[6]["during"] and ok[7]["helplines"][0]["number"] == "112" and ok[8]["disasters"][0]["state"] == "Gujarat"
    assert out[9][0] and out[10][0]
    qid = ok[0]["quakes"][0]["id"]
    _, out2, _, _ = run([("aftershock_chance", {"quake_id": max(ok[0]["quakes"], key=lambda q: q["mag"])["id"]}), ("aftershock_chance", {"quake_id": qid})])
    assert not out2[0][0] and json.loads(out2[0][1])["chances"]
