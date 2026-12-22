"""Save today's snapshot of the live lists (run daily by .github/workflows/snapshot.yml, or by hand):

    python scripts/snapshot.py

Writes data/snapshot/latest.json.gz and adds a row to data/snapshot/daily.csv. If every earthquake source fails,
nothing is overwritten and the script exits with code 1."""

from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from aapdaradar import geo, seismo, snapshot, sources  # noqa: E402


def main() -> int:
    now = datetime.now(UTC).replace(microsecond=0)
    q = sources.recent_quakes(30)
    if not q["ok"] and q["source"] in ("snapshot", "sample"):
        print("Every earthquake source failed:", q["error"])
        return 1
    ev = sources.all_events(30)
    sa = sources.sachet()
    data = {"kind": "snapshot", "made": now.isoformat(), "quake_source": q["source"], "quakes": q.items,
            "events": [e for e in ev.items if e["source"] in ("gdacs", "eonet")],
            "sachet": sa.items if sa["source"] == "sachet" else [], "errors": "; ".join(x for x in (q["error"], ev["error"], sa["error"]) if x)}
    snapshot.write(data)
    day = (now - timedelta(days=1)).date().isoformat()
    last = [x for x in q.items if x["time"][:10] == day]
    india = [x for x in last if geo.locate(x["lat"], x["lon"]).in_india]
    world45 = [x for x in last if x["mag"] >= 4.5]
    sa_box = [x for x in last if geo.in_bbox(x["lat"], x["lon"], geo.SOUTH_ASIA_BBOX)]
    big_w = max(last, key=lambda x: x["mag"], default=None)
    big_i = max(india, key=lambda x: x["mag"], default=None)
    snapshot.add_daily({
        "date": day, "quakes_world_m45": len(world45), "quakes_south_asia_m25": len(sa_box), "quakes_india": len(india),
        "max_mag_world": big_w["mag"] if big_w else "", "max_place_world": big_w["place"] if big_w else "",
        "max_mag_india": big_i["mag"] if big_i else "", "max_place_india": big_i["place"] if big_i else "",
        "energy_india_gj": round(sum(seismo.energy_j(x["mag"]) for x in india) / 1e9, 1),
        "gdacs_red": sum(1 for e in ev.items if e["source"] == "gdacs" and e["level"] == "red" and e["current"]),
        "gdacs_orange": sum(1 for e in ev.items if e["source"] == "gdacs" and e["level"] == "orange" and e["current"]),
        "eonet_open": sum(1 for e in ev.items if e["source"] == "eonet"), "sachet_alerts": len(data["sachet"])})
    print(f"Saved {len(q.items)} quakes ({q['source']}), {len(data['events'])} events, {len(data['sachet'])} SACHET alerts.")
    if data["errors"]:
        print("Warnings:", data["errors"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
