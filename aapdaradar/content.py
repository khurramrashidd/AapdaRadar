"""Checked text in English, Hindi and Urdu: helplines, official links, safety guides, past disasters in India,
the kids corner, quiz, emergency kit and relief advice (data/safety.json, data/learn.json)."""

from __future__ import annotations

import json
from functools import lru_cache

from . import CHECKED, DATA

LANGS = ("en", "hi", "ur")


@lru_cache(maxsize=8)
def _load(name: str) -> dict:
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def tr(value, lang: str = "en") -> str:
    if isinstance(value, dict):
        return value.get(lang) or value.get("en") or ""
    return "" if value is None else str(value)


def checked() -> str:
    return CHECKED


def helplines(ids: list[str] | None = None) -> list[dict]:
    rows = _load("safety")["helplines"]
    return rows if ids is None else [h for i in ids for h in rows if h["id"] == i]


def helpline(hid: str) -> dict | None:
    return next((h for h in _load("safety")["helplines"] if h["id"] == hid), None)


def links(ids: list[str] | None = None) -> list[dict]:
    rows = _load("safety")["links"]
    return rows if ids is None else [x for i in ids for x in rows if x["id"] == i]


def link(lid: str) -> dict | None:
    return next((x for x in _load("safety")["links"] if x["id"] == lid), None)


def guides() -> list[dict]:
    return _load("safety")["guides"]


def guide(gid: str) -> dict | None:
    return next((g for g in guides() if g["id"] == gid), None)


KIND_GUIDE = {"earthquake": "earthquake", "tsunami": "tsunami", "cyclone": "cyclone", "storm": "cyclone", "flood": "flood", "river": "flood",
              "rain": "flood", "landslide": "landslide", "heat": "heatwave", "cold": "coldwave", "fog": "coldwave",
              "thunderstorm": "lightning", "wind": "lightning", "wildfire": "wildfire", "air": "air", "dust": "air", "drought": "drought"}


def guide_for(kind: str) -> dict | None:
    return guide(KIND_GUIDE.get(kind, kind))


def kind_name(kind: str, lang: str = "en") -> str:
    k = _load("learn")["kinds"]
    return tr(k.get(kind) or k["other"], lang)


def kinds() -> dict:
    return _load("learn")["kinds"]


def past(kind: str | None = None, state: str | None = None) -> list[dict]:
    rows = _load("learn")["past"]
    return sorted([d for d in rows if (not kind or d["kind"] == kind) and (not state or d["state"] == state)], key=lambda d: d["date"])


def kids_explain() -> list[dict]:
    return _load("learn")["kids_explain"]


def drills() -> list[dict]:
    return _load("learn")["drills"]


def quiz(topic: str) -> list[dict]:
    return _load("learn")["quiz"][topic]


def quiz_topics() -> dict:
    return _load("learn")["quiz_topics"]


def kit() -> list[dict]:
    return _load("learn")["kit"]


def relief() -> dict:
    d = _load("learn")
    return {"donate": d["donate"], "volunteer": d["volunteer"], "scams": d["scams"]}
