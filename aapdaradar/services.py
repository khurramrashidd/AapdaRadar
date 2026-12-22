"""Rules for everything stored for signed-in people: profile, saved places, family plan, "I felt it" reports
(checked against the live quake list), quiz badges, feedback, moderation and deleting your data.

Members are stored under a scrambled code made from their email, never the email itself. A felt report keeps the
place rounded to about 1 km."""

from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime, timedelta

from . import geo, seismo
from .sources import parse_time
from .store import now_iso


class Problem(Exception):
    """A rule was broken; the message is an i18n key."""


PHONE = re.compile(r"(?:\+?91[\s-]?)?[6-9]\d{2}[\s-]?\d{3}[\s-]?\d{4}\b|\b\d{10}\b")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
LINK = re.compile(r"https?://|www\.|\b[\w-]+\.(?:com|in|org|net|co|xyz|ly|me)\b", re.I)
ROLES = ("resident", "student", "teacher", "volunteer", "responder", "official", "researcher", "other")
PLACE_KINDS = ("home", "family", "work", "school", "other")
MAX_PLACES = 10
FELT = {"not_felt": 1, "weak": 3, "light": 4, "moderate": 5, "strong": 6, "very_strong": 7, "severe": 8}
DAMAGE = ("none", "things_fell", "cracks", "heavy", "collapse")
HIDE_AT = 3


def uid_of(email: str) -> str:
    return hashlib.sha256(("aapdaradar:" + email.strip().lower()).encode()).hexdigest()[:24]


def clean(text, limit: int = 300) -> str:
    return " ".join(str(text or "").split())[:limit]


def has_contact(text: str) -> bool:
    return bool(PHONE.search(text) or EMAIL.search(text) or LINK.search(text))


# ------------------------------------------------------------------ profile
def profile(db, uid: str) -> dict | None:
    return db.get("users", uid)


def save_profile(db, uid: str, form: dict) -> dict:
    name = clean(form.get("name"), 40)
    if len(name) < 2:
        raise Problem("err_name")
    if has_contact(name):
        raise Problem("err_contact")
    role = form.get("role") or "resident"
    if role not in ROLES:
        raise Problem("err_field")
    state = form.get("state") or ""
    if state and state not in geo.states():
        raise Problem("err_field")
    row = {"name": name, "role": role, "state": state, "district": clean(form.get("district"), 60), "updated": now_iso()}
    old = db.get("users", uid)
    if old:
        if old.get("blocked"):
            raise Problem("err_blocked")
        return db.update("users", uid, **row)
    return db.insert("users", {**row, "blocked": False}, uid)


def _need(p: dict | None) -> dict:
    if not p:
        raise Problem("err_profile")
    if p.get("blocked"):
        raise Problem("err_blocked")
    return p


# ------------------------------------------------------------------ saved places
def places(db, uid: str) -> list[dict]:
    return sorted(db.where("places", uid=uid), key=lambda r: r.get("created", ""))


def add_place(db, uid: str, form: dict) -> dict:
    _need(profile(db, uid))
    if len(places(db, uid)) >= MAX_PLACES:
        raise Problem("err_too_many")
    name = clean(form.get("name"), 60)
    if len(name) < 2 or has_contact(name):
        raise Problem("err_name")
    try:
        lat, lon = float(form["lat"]), float(form["lon"])
    except (KeyError, TypeError, ValueError) as exc:
        raise Problem("err_field") from exc
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise Problem("err_field")
    kind = form.get("kind") or "home"
    if kind not in PLACE_KINDS:
        raise Problem("err_field")
    w = geo.locate(lat, lon)
    return db.insert("places", {"uid": uid, "name": name, "lat": round(lat, 4), "lon": round(lon, 4), "kind": kind,
                                "state": w.state or "", "district": w.district or "", "label": clean(form.get("label"), 80)})


def delete_place(db, uid: str, place_id: str) -> None:
    row = db.get("places", place_id)
    if not row or row["uid"] != uid:
        raise Problem("err_not_allowed")
    db.delete("places", place_id)


# ------------------------------------------------------------------ family plan
PLAN_FIELDS = ("meet_near", "meet_far", "contact_name", "contact_phone", "school", "work", "medical", "pets", "utilities", "notes")


def get_plan(db, uid: str) -> dict:
    return db.get("plans", uid) or {}


def save_plan(db, uid: str, plan: dict, kit: list[int] | None = None) -> dict:
    _need(profile(db, uid))
    row = {k: clean(plan.get(k), 300) for k in PLAN_FIELDS}
    row["kit"] = sorted({int(i) for i in (kit or []) if 0 <= int(i) < 100})
    row["updated"] = now_iso()
    if db.get("plans", uid):
        return db.update("plans", uid, **row)
    return db.insert("plans", row, uid)


# ------------------------------------------------------------------ "I felt it"
def match_quake(lat: float, lon: float, felt_time: datetime, quakes: list[dict], hours: float = 72.0) -> dict | None:
    """The quake most likely felt at a place: within `hours` before the report, estimated intensity 2 or more,
    strongest estimate first."""
    best, best_mmi = None, 1.99
    for q in quakes:
        t = parse_time(q["time"])
        if not t or t > felt_time + timedelta(minutes=5) or felt_time - t > timedelta(hours=hours):
            continue
        m, _ = seismo.mmi_at(q["mag"], geo.km(lat, lon, q["lat"], q["lon"]), q["depth"])
        if m > best_mmi:
            best, best_mmi = q, m
    return best


def add_report(db, uid: str, form: dict, quakes: list[dict], now: datetime | None = None) -> dict:
    """A felt report. It goes live at once when a real quake could have been felt there in the last three days
    (estimated intensity 2+); otherwise it waits for the admin."""
    p = _need(profile(db, uid))
    now = now or datetime.now(UTC)
    try:
        lat, lon = float(form["lat"]), float(form["lon"])
    except (KeyError, TypeError, ValueError) as exc:
        raise Problem("err_place") from exc
    felt = form.get("felt")
    if felt not in FELT:
        raise Problem("err_field")
    damage = form.get("damage") or "none"
    if damage not in DAMAGE:
        raise Problem("err_field")
    note = clean(form.get("note"), 300)
    if has_contact(note):
        raise Problem("err_contact")
    today = [r for r in db.where("reports", uid=uid) if r.get("created", "") >= (now - timedelta(days=1)).isoformat()]
    if len(today) >= 5:
        raise Problem("err_too_many")
    q = None
    if form.get("quake_id"):
        q = next((x for x in quakes if x["id"] == form["quake_id"]), None)
    q = q or match_quake(lat, lon, now, quakes)
    est = None
    if q:
        est = round(seismo.mmi_at(q["mag"], geo.km(lat, lon, q["lat"], q["lon"]), q["depth"])[0], 1)
    w = geo.locate(lat, lon)
    status = "live" if q else "pending"
    return db.insert("reports", {
        "uid": uid, "name": p["name"], "lat": round(lat, 2), "lon": round(lon, 2), "place": clean(form.get("place"), 80),
        "state": w.state or "", "district": w.district or "", "felt": felt, "mmi": FELT[felt], "damage": damage, "note": note,
        "quake_id": q["id"] if q else "", "quake_mag": q["mag"] if q else None, "quake_place": q["place"] if q else "",
        "mmi_est": est, "status": status, "hidden": False, "flags": 0})


def reports(db, quake_id: str | None = None, days: int = 30, now: datetime | None = None) -> list[dict]:
    now = now or datetime.now(UTC)
    cutoff = (now - timedelta(days=days)).isoformat()
    return [r for r in db.all("reports") if r["status"] == "live" and not r.get("hidden") and r.get("created", "") >= cutoff
            and (quake_id is None or r.get("quake_id") == quake_id)]


def flag_report(db, uid: str, report_id: str) -> int:
    _need(profile(db, uid))
    row = db.get("reports", report_id)
    if not row:
        raise Problem("err_not_found")
    if row["uid"] == uid:
        raise Problem("err_own")
    fid = f"{uid}:{report_id}"
    if not db.get("flags", fid):
        db.insert("flags", {"uid": uid, "report": report_id}, fid)
    n = len(db.where("flags", report=report_id))
    db.update("reports", report_id, flags=n, hidden=n >= HIDE_AT or row.get("hidden", False))
    return n


# ------------------------------------------------------------------ quiz and feedback
def quiz_score(questions: list[dict], picks: dict[int, int | None]) -> tuple[int, int]:
    return sum(1 for i, q in enumerate(questions) if picks.get(i) == q["answer"]), len(questions)


def award_badge(db, uid: str, topic: str, right: int, total: int) -> bool:
    """A badge for 80% or more; True only the first time."""
    if not total or right / total < 0.8:
        return False
    bid = f"{uid}:{topic}"
    if db.get("badges", bid):
        return False
    db.insert("badges", {"uid": uid, "topic": topic}, bid)
    return True


def badges(db, uid: str) -> list[str]:
    return sorted(b["topic"] for b in db.where("badges", uid=uid))


def add_feedback(db, uid: str | None, text: str, rating: int | None, lang: str) -> dict:
    text = clean(text, 1500)
    if len(text) < 5:
        raise Problem("err_short")
    return db.insert("feedback", {"uid": uid or "", "text": text, "rating": rating, "lang": lang, "done": False})


# ------------------------------------------------------------------ admin
def queues(db) -> dict[str, list[dict]]:
    rep = db.all("reports")
    return {"pending": [r for r in rep if r["status"] == "pending"],
            "flagged": [r for r in rep if r.get("flags", 0) > 0 and r["status"] != "rejected"],
            "feedback": [f for f in db.all("feedback") if not f.get("done")]}


def moderate(db, report_id: str, action: str) -> None:
    if action == "approve":
        db.update("reports", report_id, status="live", hidden=False)
    elif action == "reject":
        db.update("reports", report_id, status="rejected", hidden=True)
    elif action == "hide":
        db.update("reports", report_id, hidden=True)
    elif action == "unhide":
        db.update("reports", report_id, hidden=False, flags=0)
    else:
        raise Problem("err_field")


def close_feedback(db, fid: str) -> None:
    db.update("feedback", fid, done=True)


def block_user(db, uid: str, blocked: bool = True) -> None:
    db.update("users", uid, blocked=blocked)
    if blocked:
        for r in db.where("reports", uid=uid):
            db.update("reports", r["id"], hidden=True)


def delete_my_data(db, uid: str) -> int:
    n = 0
    for coll in ("places", "reports", "badges", "flags"):
        for r in db.where(coll, uid=uid):
            db.delete(coll, r["id"])
            n += 1
    for coll in ("plans", "users"):
        if db.get(coll, uid):
            db.delete(coll, uid)
            n += 1
    for f in db.where("feedback", uid=uid):
        db.update("feedback", f["id"], uid="")
    return n


def impact(db) -> dict:
    rep = db.all("reports")
    return {"members": len(db.all("users")), "places": len(db.all("places")), "plans": len(db.all("plans")),
            "reports": sum(1 for r in rep if r["status"] == "live"), "badges": len(db.all("badges")),
            "feedback": len(db.all("feedback"))}
