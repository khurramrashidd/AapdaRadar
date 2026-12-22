from datetime import UTC, datetime, timedelta

import pytest

from aapdaradar import services as s
from tests.conftest import member, quake

NOW = datetime(2026, 12, 22, 10, 0, tzinfo=UTC)


def test_profile_rules(db):
    uid, p = member(db)
    assert p["name"] == "Asha Patil" and s.profile(db, uid)["state"] == "Maharashtra"
    with pytest.raises(s.Problem, match="err_contact"):
        s.save_profile(db, uid, {"name": "call 9876543210"})
    with pytest.raises(s.Problem, match="err_field"):
        s.save_profile(db, uid, {"name": "Asha", "state": "Atlantis"})
    assert s.uid_of("A@X.com") == s.uid_of("a@x.com") and len(s.uid_of("a@x.com")) == 24


def test_places_and_plan(db):
    uid, _ = member(db)
    pl = s.add_place(db, uid, {"name": "Home", "lat": 18.99, "lon": 73.11})
    assert pl["district"] == "Raigad" and s.places(db, uid)[0]["id"] == pl["id"]
    other, _ = member(db, "b@x.com", "Bina")
    with pytest.raises(s.Problem, match="err_not_allowed"):
        s.delete_place(db, other, pl["id"])
    with pytest.raises(s.Problem, match="err_field"):
        s.add_place(db, uid, {"name": "Bad", "lat": 200, "lon": 1})
    for i in range(s.MAX_PLACES - 1):
        s.add_place(db, uid, {"name": f"P{i}", "lat": 19, "lon": 73})
    with pytest.raises(s.Problem, match="err_too_many"):
        s.add_place(db, uid, {"name": "One more", "lat": 19, "lon": 73})
    s.save_plan(db, uid, {"meet_near": "Temple ground", "contact_phone": "98765 43210"}, [0, 2, 2, 5])
    plan = s.get_plan(db, uid)
    assert plan["meet_near"] == "Temple ground" and plan["kit"] == [0, 2, 5]
    with pytest.raises(s.Problem, match="err_profile"):
        s.save_plan(db, "nobody", {})


def test_felt_reports_match_real_quakes(db):
    uid, _ = member(db)
    quakes = [quake("q1", (NOW - timedelta(hours=2)).isoformat(), 28.4, 84.4, 12, 6.4, "Gorkha, Nepal"),
              quake("q2", (NOW - timedelta(days=10)).isoformat(), 28.4, 84.4, 12, 7.0, "old")]
    live = s.add_report(db, uid, {"lat": 27.71, "lon": 85.32, "place": "Kathmandu", "felt": "strong", "damage": "cracks"}, quakes, NOW)
    assert live["status"] == "live" and live["quake_id"] == "q1" and live["mmi_est"] > 4 and live["lat"] == 27.71
    far = s.add_report(db, uid, {"lat": 9.93, "lon": 76.26, "place": "Kochi", "felt": "light"}, quakes, NOW)
    assert far["status"] == "pending" and far["quake_id"] == ""
    assert [r["id"] for r in s.reports(db, now=NOW)] == [live["id"]]
    with pytest.raises(s.Problem, match="err_contact"):
        s.add_report(db, uid, {"lat": 27.7, "lon": 85.3, "felt": "weak", "note": "see www.fake.com"}, quakes, NOW)
    with pytest.raises(s.Problem, match="err_field"):
        s.add_report(db, uid, {"lat": 27.7, "lon": 85.3, "felt": "boom"}, quakes, NOW)
    for i in range(3):
        u, _ = member(db, f"f{i}@x.com", f"Flagger {i}")
        s.flag_report(db, u, live["id"])
    assert s.reports(db, now=NOW) == [] and s.queues(db)["flagged"]
    with pytest.raises(s.Problem, match="err_own"):
        s.flag_report(db, uid, live["id"])
    s.moderate(db, far["id"], "approve")
    assert {r["id"] for r in s.reports(db, now=NOW)} == {far["id"]}


def test_report_limit(db):
    uid, _ = member(db)
    q = [quake("q1", (NOW - timedelta(hours=1)).isoformat(), 19.0, 73.0, 10, 4.5, "near Mumbai")]
    for _ in range(5):
        s.add_report(db, uid, {"lat": 19.0, "lon": 73.0, "felt": "light"}, q, NOW)
    with pytest.raises(s.Problem, match="err_too_many"):
        s.add_report(db, uid, {"lat": 19.0, "lon": 73.0, "felt": "light"}, q, NOW)


def test_badges_feedback_block_delete(db):
    from aapdaradar import content

    uid, _ = member(db)
    qs = content.quiz("earthquake")
    right, total = s.quiz_score(qs, {i: q["answer"] for i, q in enumerate(qs)})
    assert right == total and s.award_badge(db, uid, "earthquake", right, total) and not s.award_badge(db, uid, "earthquake", right, total)
    assert not s.award_badge(db, uid, "weather", 3, 5)
    assert s.badges(db, uid) == ["earthquake"]
    s.add_feedback(db, uid, "Very useful in the floods", 5, "en")
    with pytest.raises(s.Problem, match="err_short"):
        s.add_feedback(db, uid, "ok", None, "en")
    s.add_place(db, uid, {"name": "Home", "lat": 18.99, "lon": 73.11})
    s.save_plan(db, uid, {"notes": "x"})
    s.block_user(db, uid)
    with pytest.raises(s.Problem, match="err_blocked"):
        s.save_profile(db, uid, {"name": "Asha again"})
    assert s.delete_my_data(db, uid) >= 4
    assert s.profile(db, uid) is None and s.places(db, uid) == [] and s.get_plan(db, uid) == {}
    assert s.impact(db)["members"] == 0
