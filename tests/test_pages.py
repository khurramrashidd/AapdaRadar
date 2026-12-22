from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from aapdaradar import i18n

APP = str(Path(__file__).resolve().parent.parent / "app.py")
PAGES = ["home", "digest", "quakes", "alerts", "india", "near", "weather", "tsunami", "aftershocks", "trends", "history", "safety", "prepare",
         "relief", "report", "past", "kids", "sitrep", "lite", "impact", "account", "feedback", "about"]
ADMIN = "khurramrashid0786@gmail.com"
SAMPLE = set(i18n.S["data_sample"])


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setenv("AAPDARADAR_DEV_LOGIN", "1")
    monkeypatch.setenv("AAPDARADAR_AI_OFFLINE", "1")
    monkeypatch.setenv("AAPDARADAR_NET_OFFLINE", "1")
    st.cache_resource.clear()
    st.cache_data.clear()
    yield
    st.cache_resource.clear()


def app(page="home", lang="en", email="", state=None):
    at = AppTest.from_file(APP, default_timeout=90)
    at.session_state["lang"] = lang
    if email:
        at.session_state["dev_email"] = email
    for k, v in (state or {}).items():
        at.session_state[k] = v
    at.switch_page(f"views/{page}.py")
    return at.run()


def ok(at, page=""):
    assert not at.exception, (page, [e.value for e in at.exception])
    errs = [e.value for e in at.error if e.value not in SAMPLE]
    assert not errs, (page, errs)


def with_profile(email="asha@example.com"):
    from aapdaradar import services, ui

    uid = services.uid_of(email)
    services.save_profile(ui.db(), uid, {"name": "Asha Patil", "role": "resident", "state": "Maharashtra"})
    return uid


@pytest.mark.parametrize("lang", ["en", "hi", "ur"])
@pytest.mark.parametrize("page", PAGES)
def test_every_page_renders_for_guests(page, lang):
    at = app(page, lang)
    ok(at, page)
    if page in ("home", "quakes"):
        assert any(e.value in SAMPLE for e in at.error)  # offline data is clearly labelled


def test_every_page_renders_signed_in():
    with_profile()
    for page in PAGES:
        ok(app(page, "en", email="asha@example.com"), page)


def test_admin_only_for_admin():
    at = app("admin", email="someone@example.com")
    assert not at.exception and not any("Storage" in c.value for c in at.caption)
    adm = app("admin", email=ADMIN)
    ok(adm)
    assert any("Storage" in c.value for c in adm.caption)


def type_place(at, key, text="27.70, 85.32"):
    at.text_input(key=f"{key}_q").set_value(text)
    return at.run()


def test_near_me_with_lat_lon():
    at = app("near")
    at = type_place(at, "near")
    ok(at)
    assert any("27.700" in m.value for m in at.markdown)


def test_india_drill_down_to_district():
    at = app("india", state={"in_state": "Gujarat"})
    ok(at)
    at.selectbox(key="in_district").set_value("Kutch")
    at.run()
    ok(at)
    assert any("Kutch" in m.value for m in at.markdown)


def test_quake_explain_and_unusual():
    at = app("quakes", state={"qk_region": "south_asia", "qk_days": 30})
    ok(at)
    [b for b in at.button if b.label == "Explain this"][0].click()
    at.run()
    ok(at)
    assert any("magnitude" in m.value.lower() for m in at.markdown)


def test_aftershocks_page_has_table():
    at = app("aftershocks")
    ok(at)
    assert at.dataframe


def test_felt_report_flow():
    with_profile()
    at = app("report", email="asha@example.com")
    at = type_place(at, "rp", "28.30, 84.40")
    ok(at)
    [b for b in at.button if "Send" in b.label][0].click()
    at.run()
    ok(at)
    assert any("Thank you" in s.value for s in list(at.success) + list(at.info))


def test_kids_quiz_badge():
    from aapdaradar import content

    with_profile()
    at = app("kids", email="asha@example.com")
    for i, q in enumerate(content.quiz("earthquake")):
        at.radio(key=f"kd_earthquake_{i}").set_value(q["answer"])
    [b for b in at.button if "Check my answers" in b.label][0].click()
    at.run()
    ok(at)
    assert any("badge" in s.value for s in at.success)


def test_signed_in_plan_saves():
    uid = with_profile()
    at = app("prepare", email="asha@example.com")
    at.text_input(key="pl_meet_near_1").set_value("School ground")
    at.checkbox(key="pl_kit_0_1").check()
    [b for b in at.button if b.label == "Save"][0].click()
    at.run()
    ok(at)
    from aapdaradar import services, ui

    plan = services.get_plan(ui.db(), uid)
    assert plan["meet_near"] == "School ground" and plan["kit"] == [0]
