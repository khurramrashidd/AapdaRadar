import re

import pytest

from aapdaradar import content, i18n

DEV = re.compile(r"[\u0900-\u097F]")
ARABIC = re.compile(r"[\u0600-\u06FF]")


def walk(obj):
    if isinstance(obj, dict):
        if {"en", "hi", "ur"} <= set(obj):
            yield obj
        else:
            for v in obj.values():
                yield from walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk(v)


@pytest.mark.parametrize("name", ["safety", "learn", "zones"])
def test_three_languages_in_the_right_script(name):
    texts = list(walk(content._load(name)))
    assert texts
    for t in texts:
        assert t["en"] and t["hi"] and t["ur"], t
        if not re.search(r"[A-Za-z]", t["en"]):
            continue  # numbers like "112"
        assert DEV.search(t["hi"]), t["hi"]
        assert ARABIC.search(t["ur"]), t["ur"]
        assert not DEV.search(t["en"]) and not ARABIC.search(t["en"]), t["en"]


def test_interface_strings():
    for key, row in i18n.S.items():
        assert len(row) == 3 and all(row), key
        assert not ARABIC.search(row[0]) and not DEV.search(row[0]), key
    assert i18n.translate("nope") == "nope"


def test_guides_helplines_links_past_quiz():
    ids = {g["id"] for g in content.guides()}
    assert {"earthquake", "tsunami", "cyclone", "flood", "landslide", "heatwave", "coldwave", "lightning", "wildfire", "air", "drought"} <= ids
    for g in content.guides():
        assert g["before"] and g["during"] and g["after"]
    assert content.helpline("112")["number"] == "112" and content.helpline("1078")
    assert all(x["url"].startswith("https://") for x in content.links())
    assert content.guide_for("river")["id"] == "flood" and content.guide_for("fog")["id"] == "coldwave"
    past = content.past()
    assert len(past) >= 20 and past == sorted(past, key=lambda d: d["date"])
    assert content.past(kind="tsunami")[0]["year"] == 2004 and content.past(state="Gujarat")
    for topic in content.quiz_topics():
        for q in content.quiz(topic):
            assert 0 <= q["answer"] < len(q["options"])
    assert content.kind_name("cyclone", "hi") == "चक्रवात" and content.kind_name("zzz") == "Other"
    assert len(content.kit()) >= 12 and content.relief()["scams"]
