"""The daily snapshot: a saved copy of the live lists, so the app still shows something (clearly labelled) when every
source is down, and a growing daily summary for long-term trends.

- data/snapshot/latest.json.gz   quakes (30 days, South Asia M2.5+ and world M4.5+), GDACS and EONET events, SACHET alerts
- data/snapshot/daily.csv        one row a day: counts and the largest quake, India and the world

The GitHub Action (.github/workflows/snapshot.yml) runs scripts/snapshot.py once a day and commits both files.
Until it has run, data/snapshot/sample.json.gz (made-up test data, labelled "sample" everywhere) is used."""

from __future__ import annotations

import csv
import gzip
import io
import json
from datetime import UTC, datetime
from functools import lru_cache

from . import DATA

FOLDER = DATA / "snapshot"
LATEST = FOLDER / "latest.json.gz"
SAMPLE = FOLDER / "sample.json.gz"
DAILY = FOLDER / "daily.csv"
DAILY_FIELDS = ["date", "quakes_world_m45", "quakes_south_asia_m25", "quakes_india", "max_mag_world", "max_place_world",
                "max_mag_india", "max_place_india", "energy_india_gj", "gdacs_red", "gdacs_orange", "eonet_open", "sachet_alerts"]


def _read(path) -> dict | None:
    try:
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


@lru_cache(maxsize=1)
def load() -> dict:
    """The latest snapshot, else the sample one. Always has: kind ("snapshot" or "sample"), made, quakes, events, sachet."""
    for path, kind in ((LATEST, "snapshot"), (SAMPLE, "sample")):
        data = _read(path)
        if data:
            data.setdefault("kind", kind)
            for k in ("quakes", "events", "sachet"):
                data.setdefault(k, [])
            return data
    return {"kind": "sample", "made": "", "quakes": [], "events": [], "sachet": []}


def write(data: dict, path=LATEST) -> None:
    FOLDER.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))
    load.cache_clear()


def daily_rows() -> list[dict]:
    if not DAILY.exists():
        return []
    with DAILY.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def add_daily(row: dict) -> None:
    rows = [r for r in daily_rows() if r["date"] != row["date"]] + [{k: row.get(k, "") for k in DAILY_FIELDS}]
    rows.sort(key=lambda r: r["date"])
    buf = io.StringIO()
    w = csv.DictWriter(buf, DAILY_FIELDS)
    w.writeheader()
    w.writerows(rows)
    FOLDER.mkdir(parents=True, exist_ok=True)
    DAILY.write_text(buf.getvalue(), encoding="utf-8")


def made_text(data: dict | None = None) -> str:
    data = data or load()
    try:
        return datetime.fromisoformat(data["made"]).astimezone(UTC).strftime("%d %b %Y %H:%M UTC")
    except (KeyError, ValueError):
        return ""
