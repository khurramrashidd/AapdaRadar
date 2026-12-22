import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["AAPDARADAR_AI_OFFLINE"] = "1"
os.environ["AAPDARADAR_NET_OFFLINE"] = "1"
os.environ.pop("FIREBASE_SERVICE_ACCOUNT", None)

import pytest  # noqa: E402

from aapdaradar import sources, store  # noqa: E402


@pytest.fixture
def db():
    return store.MemoryStore()


@pytest.fixture(autouse=True)
def fresh_cache():
    sources.clear_cache()
    yield
    sources.clear_cache()


def member(db, email="asha@example.com", name="Asha Patil", state="Maharashtra"):
    from aapdaradar import services

    uid = services.uid_of(email)
    return uid, services.save_profile(db, uid, {"name": name, "role": "resident", "state": state, "district": "Raigad"})


def quake(i="q1", t="2026-12-21T10:00:00+00:00", lat=28.4, lon=84.4, depth=12.0, mag=6.0, place="Gorkha, Nepal", source="usgs", **kw):
    return sources.quake(id=i, time=t, lat=lat, lon=lon, depth=depth, mag=mag, place=place, source=source, **kw)
