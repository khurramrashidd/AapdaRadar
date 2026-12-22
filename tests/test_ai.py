import re

from aapdaradar import ai
from tests.conftest import quake


def test_crisis_and_emergency_first():
    for lang, text in (("en", "I want to die after losing my house"), ("hi", "मैं आत्महत्या कर लूँगा"), ("ur", "میں خودکشی کر لوں گا")):
        a = ai.ask(text, lang, allow_cloud=False)
        assert a.crisis and "14416" in a.text
    e = ai.ask("my father is trapped under the wall", "en", allow_cloud=False)
    assert e.emergency and "112" in e.text


def test_quake_explainer_offline_in_three_languages():
    q = quake(mag=6.4, depth=12, lat=30.7, lon=79.1, place="Chamoli, Uttarakhand, India")
    for lang, rx in (("en", r"[A-Za-z]"), ("hi", r"[\u0900-\u097F]"), ("ur", r"[\u0600-\u06FF]")):
        a = ai.explain_quake(q, lang, near=("Dehradun", 30.32, 78.03), allow_cloud=False)
        assert a.provider == "rules" and re.search(rx, a.text) and "6.4" in a.text
    en = ai.explain_quake(q, "en", allow_cloud=False).text
    assert "zone" in en and "Uttarakhand" in en and "aftershock" in en


def test_event_and_place_and_questions():
    e = {"kind": "cyclone", "title": "Cyclone over Bay of Bengal", "level": "orange", "severity": "120 km/h", "source": "gdacs", "country": "India"}
    assert "orange" in ai.explain_event(e, "en", allow_cloud=False).text.lower()
    p = ai.explain_place("Panvel", [("heat", "heatwave")], None, 3, "hi", allow_cloud=False)
    assert re.search(r"[\u0900-\u097F]", p.text)
    a = ai.ask("What should I do during a flood?", "en", allow_cloud=False)
    assert "Flood" in a.text
    pr = ai.ask("Can you predict when the next big earthquake will hit Delhi?", "en", allow_cloud=False)
    assert "No one can predict" in pr.text
    assert ai.ask("hello", "ur", allow_cloud=False).text
