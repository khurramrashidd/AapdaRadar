"""AapdaRadar MCP server (official MCP Python SDK). Live earthquakes, disaster alerts, place risks, seismic zones,
aftershock chances and safety guides for Claude Desktop, Claude Code, VS Code, Cursor or any MCP app:

    python mcp_server.py               # stdio
    python mcp_server.py --http        # Streamable HTTP on http://127.0.0.1:8000/mcp

Read-only: it fetches the same free public sources as the app (USGS, EMSC, NCS, GDACS, NASA EONET, NDMA SACHET,
MET Norway, NASA, GEOGLOWS) and stores nothing."""

from __future__ import annotations

import argparse
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from . import APP_FULL, APP_NAME, APP_VERSION, REPO_URL, content, geo, hazards, seismo, sources

LIVE = ToolAnnotations(readOnlyHint=True, openWorldHint=True, idempotentHint=True)
OFFLINE = ToolAnnotations(readOnlyHint=True, openWorldHint=False, idempotentHint=True)
Lang = Literal["en", "hi", "ur"]
Hazard = Literal["earthquake", "tsunami", "cyclone", "flood", "landslide", "heatwave", "coldwave", "lightning", "wildfire", "air", "drought"]
INSTRUCTIONS = (
    "AapdaRadar is a live disaster and earthquake radar for India and the world. Tools: recent earthquakes (latest_quakes), "
    "quakes near a place (quakes_near) and how strongly each may have been felt there, the seismic zone of an Indian place "
    "(seismic_zone), aftershock chances after a quake (aftershock_chance), unusual quakes with reasons (unusual_quakes), "
    "earthquake hot zones (hot_zones), disaster alerts from GDACS, NASA EONET and NDMA SACHET (disaster_alerts), a place's "
    "heat, cold, rain, wind, air quality and river flood outlook (place_risks), region trends with the b-value (region_trends), "
    "safety guides (safety_guide), helplines and past disasters in India (past_disasters). Nobody can predict earthquakes: never "
    "claim to. Tell people in danger to call 112, and to follow official warnings from NDMA, IMD, NCS and INCOIS."
)


def _q(q: dict) -> dict:
    return {k: q[k] for k in ("id", "time", "mag", "mag_type", "depth", "lat", "lon", "place", "sources", "url", "tsunami", "alert", "felt")}


def _place(place: str | None, lat: float | None, lon: float | None) -> tuple[str, float, float]:
    if lat is not None and lon is not None:
        return place or f"{lat:.3f}, {lon:.3f}", lat, lon
    if not place:
        raise ToolError("Give a place name, or lat and lon.")
    hits = sources.geocode(place, 5)
    if not hits:
        raise ToolError(f"Place not found: {place}")
    h = hits[0]
    return ", ".join(x for x in (h["name"], h["admin1"], h["country"]) if x), h["lat"], h["lon"]


def build_server(log_level: str = "INFO") -> MCPServer:
    server = MCPServer(APP_NAME, title=APP_FULL, instructions=INSTRUCTIONS, website_url=REPO_URL, version=APP_VERSION,
                       log_level=log_level)

    @server.tool(annotations=LIVE)
    def latest_quakes(days: Annotated[int, Field(ge=1, le=30)] = 7, min_mag: Annotated[float, Field(ge=0, le=9)] = 4.0,
                      region: Literal["world", "south_asia", "india"] = "india", limit: Annotated[int, Field(ge=1, le=200)] = 50) -> dict:
        """Recent earthquakes from USGS, EMSC and India's NCS, merged without duplicates, newest first."""
        f = sources.recent_quakes(30)
        cut = (datetime.now(UTC) - timedelta(days=days)).isoformat()
        rows = [q for q in f.items if q["time"] >= cut and q["mag"] >= min_mag]
        if region == "south_asia":
            rows = [q for q in rows if geo.in_bbox(q["lat"], q["lon"], geo.SOUTH_ASIA_BBOX)]
        elif region == "india":
            rows = [q for q in rows if geo.locate(q["lat"], q["lon"]).in_india or geo.in_bbox(q["lat"], q["lon"], geo.INDIA_BBOX)]
        return {"source": f["source"], "warning": f["error"], "count": len(rows), "quakes": [_q(q) for q in rows[:limit]]}

    @server.tool(annotations=LIVE)
    def quakes_near(place: str | None = None, lat: float | None = None, lon: float | None = None,
                    radius_km: Annotated[float, Field(ge=10, le=2000)] = 300, days: Annotated[int, Field(ge=1, le=30)] = 30) -> dict:
        """Quakes near a place in the last days, with distance and the estimated shaking there (MMI, Allen-Wald-Worden 2012)."""
        name, la, lo = _place(place, lat, lon)
        cut = (datetime.now(UTC) - timedelta(days=days)).isoformat()
        rows = []
        for q in sources.recent_quakes(30).items:
            d = geo.km(la, lo, q["lat"], q["lon"])
            if d <= radius_km and q["time"] >= cut:
                m = seismo.mmi_at(q["mag"], d, q["depth"])[0]
                rows.append({**_q(q), "distance_km": round(d), "direction": geo.bearing(la, lo, q["lat"], q["lon"]),
                             "est_shaking": seismo.mmi_label(m)})
        return {"place": name, "lat": la, "lon": lo, "count": len(rows), "quakes": rows[:100]}

    @server.tool(annotations=LIVE)
    def seismic_zone(place: str | None = None, lat: float | None = None, lon: float | None = None) -> dict:
        """Seismic zone (IS 1893 Part 1: 2016, the code in force) from the nearest town on the official BIS list."""
        name, la, lo = _place(place, lat, lon)
        z = geo.zone_at(la, lo)
        w = geo.locate(la, lo)
        keep = ("zone", "town", "town_state", "km", "sure", "nearby_higher", "code")
        return {"place": name, "state": w.state, "district": w.district, **{k: z[k] for k in keep},
                "meaning": z["info"]["en"], "note": geo.zones()["note"]["en"]}

    @server.tool(annotations=LIVE)
    def aftershock_chance(quake_id: str) -> dict:
        """Chance of aftershocks of M3+, M5+ and as big as the mainshock in the next day, week and month (Reasenberg-Jones,
        updated with aftershocks seen so far). Use an id from latest_quakes."""
        qs = sources.recent_quakes(30).items
        main = next((q for q in qs if q["id"] == quake_id), None)
        if not main:
            raise ToolError("Quake not found in the last 30 days.")
        fc = seismo.aftershock_forecast(main, qs)
        return {"mainshock": _q(main), "zone_km": fc["zone_km"], "aftershocks_seen": fc["seen"], "params": fc["params"],
                "chances": fc["rows"], "note": "Probabilities from a statistical model; nobody can predict a specific earthquake."}

    @server.tool(annotations=LIVE)
    def unusual_quakes(region: Literal["world", "south_asia"] = "south_asia", lang: Lang = "en") -> dict:
        """The most unusual recent quakes (Isolation Forest on strength, depth and remoteness) with plain reasons."""
        qs = sources.recent_quakes(30).items
        if region == "south_asia":
            qs = [q for q in qs if geo.in_bbox(q["lat"], q["lon"], geo.SOUTH_ASIA_BBOX)]
        return {"quakes": [{**_q(q), "anomaly": q["anomaly"], "reasons": q["reasons"]} for q in seismo.unusual(qs, lang=lang)[:20]]}

    @server.tool(annotations=LIVE)
    def hot_zones(region: Literal["world", "south_asia"] = "south_asia", eps_km: Annotated[float, Field(ge=20, le=500)] = 150) -> dict:
        """Earthquake hot zones from DBSCAN on great-circle distances over the last 30 days."""
        qs = sources.recent_quakes(30).items
        if region == "south_asia":
            qs = [q for q in qs if geo.in_bbox(q["lat"], q["lon"], geo.SOUTH_ASIA_BBOX)]
        _, zones = seismo.hot_zones(qs, eps_km)
        return {"zones": [{"name": z.name, "count": z.count, "max_mag": z.max_mag, "lat": z.lat, "lon": z.lon,
                           "energy_share": z.energy_share} for z in zones[:20]]}

    @server.tool(annotations=LIVE)
    def disaster_alerts(country: str | None = "India", kind: str | None = None, days: Annotated[int, Field(ge=1, le=60)] = 14,
                        include_sachet: bool = True) -> dict:
        """Current alerts: GDACS (cyclones, floods, droughts, volcanoes, wildfires, quakes), NASA EONET events and, for India,
        NDMA SACHET official alerts."""
        ev = sources.all_events(days).items
        if country:
            ev = [e for e in ev if country.lower() in (e.get("country") or "").lower()
                  or (country.lower() == "india" and e["lat"] is not None and geo.locate(e["lat"], e["lon"]).in_india)]
        if kind:
            ev = [e for e in ev if e["kind"] == kind]
        out = {"events": ev[:100]}
        if include_sachet and (not country or country.lower() == "india"):
            out["sachet"] = [s for s in sources.sachet().items if not kind or s["kind"] == kind][:60]
        return out

    @server.tool(annotations=LIVE)
    def place_risks(place: str | None = None, lat: float | None = None, lon: float | None = None) -> dict:
        """Next week's heatwave and cold wave (IMD criteria vs 10-year normal), heavy rain, wind, air quality (CPCB AQI from PM)
        and river flood outlook (GEOGLOWS vs 10 years) for a place."""
        name, la, lo = _place(place, lat, lon)
        out: dict = {"place": name}
        try:
            fc = sources.forecast(la, lo)
            try:
                past = sources.normals(la, lo)
            except Exception:  # noqa: BLE001
                past = None
            out["days"] = hazards.heat_days(fc, past)
        except Exception as exc:  # noqa: BLE001
            out["weather_error"] = str(exc)[:160]
            out["days"] = []
        try:
            out["air"] = hazards.aqi(sources.air(la, lo))
        except Exception as exc:  # noqa: BLE001
            out["air_error"] = str(exc)[:160]
            out["air"] = {}
        try:
            r = hazards.river_outlook(sources.river(la, lo))
            out["river"] = {k: v for k, v in r.items() if k != "series"}
        except Exception as exc:  # noqa: BLE001
            out["river_error"] = str(exc)[:160]
            out["river"] = {}
        out["risks"] = hazards.place_risks(out["days"], out["air"], out["river"])
        return out

    @server.tool(annotations=LIVE)
    def region_trends(place: str | None = None, lat: float | None = None, lon: float | None = None,
                      radius_km: Annotated[float, Field(ge=50, le=1500)] = 300, min_mag: Annotated[float, Field(ge=2.5, le=7)] = 4.0,
                      since: Annotated[int, Field(ge=1900, le=2026)] = 1973) -> dict:
        """Long-term activity around a place from the USGS catalogue: counts, biggest quakes, energy and Gutenberg-Richter b-value."""
        name, la, lo = _place(place, lat, lon)
        rows = sources.history(la, lo, radius_km, min_mag, since).items
        st = seismo.region_stats(rows)
        big = sorted(rows, key=lambda q: -q["mag"])[:10]
        return {"place": name, "radius_km": radius_km, "since": since, **st, "energy": seismo.energy_text(st["energy_j"]),
                "biggest": [_q(q) for q in big]}

    @server.tool(annotations=OFFLINE)
    def safety_guide(hazard: Hazard, lang: Lang = "en") -> dict:
        """What to do before, during and after a hazard (checked against NDMA guidance)."""
        g = content.guide(hazard)
        return {"hazard": content.tr(g["title"], lang), **{k: [content.tr(x, lang) for x in g[k]] for k in ("before", "during", "after")}}

    @server.tool(annotations=OFFLINE)
    def helplines(lang: Lang = "en") -> dict:
        """India's emergency and disaster helplines (112, NDMA 1078, state 1070, district 1077, NDRF and more)."""
        return {"helplines": [{"number": h["number"], "name": content.tr(h["name"], lang)} for h in content.helplines()],
                "links": [{"name": x["name"], "url": x["url"], "what": content.tr(x["what"], lang)} for x in content.links()]}

    @server.tool(annotations=OFFLINE)
    def past_disasters(state: str | None = None, kind: str | None = None, lang: Lang = "en") -> dict:
        """Major past disasters in India since 1897 with their lessons (approximate figures)."""
        return {"disasters": [{"date": d["date"], "kind": d["kind"], "name": content.tr(d["name"], lang), "place": d["place"],
                               "state": d["state"], "strength": d["strength"], "deaths": content.tr(d["deaths"], lang),
                               "lesson": content.tr(d["lesson"], lang)} for d in content.past(kind, state)]}

    @server.resource("aapdaradar://about", name="about", title="About AapdaRadar", mime_type="text/markdown",
                     description="What AapdaRadar is, its sources and the SDGs it serves")
    def about() -> str:
        return (f"# {APP_FULL}\n\nA free live disaster and earthquake radar for India by Ibtidaa Tech, from the whole country down "
                "to a village. Sources: USGS, EMSC, NCS India, GDACS, NASA EONET, NDMA SACHET and MET Norway, NASA, GEOGLOWS. It serves UN SDG 11 "
                "(Sustainable Cities and Communities), SDG 13 (Climate Action) and SDG 3 (Good Health and Well-being).\n\n"
                f"Source code: {REPO_URL}")

    @server.prompt(title="Is my place safe this week?")
    def my_place(place: str, lang: str = "en") -> str:
        return (f"Call place_risks, quakes_near and seismic_zone for this place. Answer in language '{lang}': the main risks this "
                "week, recent quakes that may have been felt, the seismic zone, and two things to do. Point to official warnings."
                f"\n\nPlace: {place}")

    @server.prompt(title="Explain a big earthquake")
    def explain_quake(quake_id: str, lang: str = "en") -> str:
        return (f"Use latest_quakes to find quake {quake_id}, then aftershock_chance. Explain in language '{lang}' how strong it "
                "was, what its depth means, who may have felt it, the aftershock chances, and what people should do now.")

    return server


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="AapdaRadar MCP server (live earthquakes, disaster alerts and place risks).")
    parser.add_argument("--http", action="store_true", help="serve Streamable HTTP instead of stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    server = build_server()
    if args.http:
        print(f"AapdaRadar MCP server on http://{args.host}:{args.port}/mcp  (Ctrl+C to stop)", flush=True)
        server.run("streamable-http", host=args.host, port=args.port)
    else:
        server.run("stdio")


if __name__ == "__main__":
    main()
