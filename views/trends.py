from collections import Counter

import altair as alt
import streamlit as st

from aapdaradar import geo, seismo, snapshot, sources, ui

t, L = ui.t, ui.L

ui.hero(t("nav_trends"),
        L("How active a region is: earthquakes per year, energy released, and the Gutenberg-Richter b-value (how often small quakes happen "
          "compared with big ones). Compare two places side by side.",
          "कोई क्षेत्र कितना सक्रिय है: हर साल भूकंप, निकली ऊर्जा, और गुटेनबर्ग-रिक्टर b-मान (छोटे भूकंप बड़ों की तुलना में कितनी बार आते हैं)। "
          "दो जगहों की तुलना करें।",
          "کوئی خطہ کتنا سرگرم ہے: ہر سال زلزلے، نکلی توانائی، اور گوٹن برگ رکٹر b-قدر (چھوٹے زلزلے بڑوں کے مقابلے میں کتنی بار آتے ہیں)۔ "
          "دو جگہوں کا موازنہ کریں۔"))


def region_data(place: dict, radius: float, minmag: float, since: int) -> list[dict] | None:
    if not ui.use_data():
        return None
    try:
        f = sources.history(place["lat"], place["lon"], radius, minmag, since)
    except Exception as exc:  # noqa: BLE001
        st.warning(L("The USGS catalogue is not reachable right now.", "USGS कैटलॉग अभी नहीं मिल रहा।", "USGS کیٹلاگ ابھی نہیں مل رہا۔") + f" {str(exc)[:80]}")
        return None
    return f.items


def gr_chart(rows: list[dict], gr) -> None:
    pts = [{"m": m, "n": n} for m, n in seismo.gr_points([q["mag"] for q in rows]) if n > 0]
    if not pts:
        return
    layers = [alt.Chart(alt.Data(values=pts)).mark_point(filled=True, size=40, color="#0F4784").encode(
        x=alt.X("m:Q", title=t("magnitude")), y=alt.Y("n:Q", scale=alt.Scale(type="log"), title=L("Quakes this size or bigger", "इतने या बड़े भूकंप", "اتنے یا بڑے زلزلے")))]
    if gr.b:
        fit = [{"m": p["m"], "n": 10 ** (gr.a - gr.b * p["m"])} for p in pts if p["m"] >= gr.mc]
        layers.append(alt.Chart(alt.Data(values=fit)).mark_line(color="#F2A93B", strokeWidth=2.5).encode(x="m:Q", y="n:Q"))
    st.altair_chart(alt.layer(*layers).properties(height=300), width="stretch")


def yearly(rows: list[dict]) -> None:
    by = Counter(q["time"][:4] for q in rows)
    if by:
        st.bar_chart({y: by[y] for y in sorted(by)}, x_label=L("Year", "साल", "سال"), y_label=L("Quakes", "भूकंप", "زلزلے"), height=240, color="#0F4784")


def summary(rows: list[dict]) -> dict:
    s = seismo.region_stats(rows)
    ui.stats([(L("Quakes", "भूकंप", "زلزلے"), s["count"]), ("M5+", s["m5"]), ("M6+", s["m6"]),
              (L("Largest", "सबसे बड़ा", "سب سے بڑا"), f"M {s['max_mag']:.1f}" if s["max_mag"] else "-"),
              ("b", f"{s['b']:.2f} ± {s['b_sigma']:.2f}" if s["b"] else "-"), ("Mc", s["mc"] or "-"),
              (L("Energy", "ऊर्जा", "توانائی"), seismo.energy_text(s["energy_j"]) if rows else "-")])
    return s


def b_note(s: dict) -> None:
    if not s["b"]:
        st.caption(L("Too few quakes for a b-value.", "b-मान के लिए बहुत कम भूकंप।", "b-قدر کے لیے بہت کم زلزلے۔"))
        return
    word = (L("lower than the usual 1.0: relatively more big quakes, often seen where stress is high", "सामान्य 1.0 से कम: बड़े भूकंप अपेक्षाकृत ज़्यादा, अक्सर जहाँ दबाव ज़्यादा हो",
              "معمول کے 1.0 سے کم: بڑے زلزلے نسبتاً زیادہ، اکثر جہاں دباؤ زیادہ ہو") if s["b"] < 0.85 else
            L("higher than the usual 1.0: relatively more small quakes, as in swarms", "सामान्य 1.0 से ज़्यादा: छोटे भूकंप अपेक्षाकृत ज़्यादा, जैसे झुंड में",
              "معمول کے 1.0 سے زیادہ: چھوٹے زلزلے نسبتاً زیادہ، جیسے جھنڈ میں") if s["b"] > 1.15 else
            L("close to the usual 1.0", "सामान्य 1.0 के क़रीब", "معمول کے 1.0 کے قریب"))
    st.caption(L(f"b = {s['b']:.2f}: {word}. Completeness Mc = {s['mc']} (maximum curvature + 0.2); {'reliable' if s['b_reliable'] else 'few quakes, treat with care'}.",
                 f"b = {s['b']:.2f}: {word}। पूर्णता Mc = {s['mc']} (अधिकतम वक्रता + 0.2); {'भरोसेमंद' if s['b_reliable'] else 'कम भूकंप, सावधानी से देखें'}।",
                 f"b = {s['b']:.2f}: {word}۔ مکمل پن Mc = {s['mc']} (زیادہ سے زیادہ خم + 0.2)؛ {'قابل اعتماد' if s['b_reliable'] else 'کم زلزلے، احتیاط سے دیکھیں'}۔"))


tabs = st.tabs([L("One region", "एक क्षेत्र", "ایک خطہ"), L("Compare two", "दो की तुलना", "دو کا موازنہ"), L("India, day by day", "भारत, दिन-ब-दिन", "ہندوستان، روز بہ روز"),
                L("Last 30 days", "पिछले 30 दिन", "پچھلے 30 دن")])
with tabs[0]:
    place = ui.place_picker("tr1", show_save=False)
    c1, c2, c3 = st.columns(3)
    radius = c1.select_slider(L("Radius", "दायरा", "دائرہ"), [100, 200, 300, 500, 800], value=300, key="tr_r", format_func=lambda x: f"{x} km")
    minmag = c2.select_slider(t("magnitude"), [3.0, 3.5, 4.0, 4.5, 5.0], value=4.0, key="tr_m")
    since = c3.select_slider(L("Since", "से", "سے"), [1900, 1950, 1973, 1990, 2000, 2010, 2020], value=1973, key="tr_s")
    if place:
        rows = region_data(place, float(radius), float(minmag), int(since))
        if rows is not None:
            s = summary(rows)
            b_note(s)
            c1, c2 = st.columns(2)
            with c1:
                gr_chart(rows, seismo.b_value([q["mag"] for q in rows]))
            with c2:
                yearly(rows)
            st.caption(L("USGS catalogue; small quakes are missing in early years, so counts rise over time partly because detection improved.",
                         "USGS कैटलॉग; शुरुआती सालों में छोटे भूकंप दर्ज नहीं, इसलिए गिनती कुछ हद तक बेहतर पहचान से बढ़ती है।",
                         "USGS کیٹلاگ؛ ابتدائی سالوں میں چھوٹے زلزلے درج نہیں، اس لیے گنتی کچھ حد تک بہتر شناخت سے بڑھتی ہے۔"))
with tabs[1]:
    c1, c2 = st.columns(2)
    with c1:
        a = ui.place_picker("trA", show_save=False)
    with c2:
        b = ui.place_picker("trB", show_save=False)
    radius2 = st.select_slider(L("Radius for both", "दोनों का दायरा", "دونوں کا دائرہ"), [100, 200, 300, 500], value=200, key="tr_r2", format_func=lambda x: f"{x} km")
    if a and b:
        ra, rb = region_data(a, float(radius2), 4.0, 1973), region_data(b, float(radius2), 4.0, 1973)
        if ra is not None and rb is not None:
            sa_, sb_ = seismo.region_stats(ra), seismo.region_stats(rb)
            za = geo.zone_at(a["lat"], a["lon"])["zone"] if a.get("in_india") else "-"
            zb = geo.zone_at(b["lat"], b["lon"])["zone"] if b.get("in_india") else "-"
            st.dataframe([{"": L("Quakes M4+ since 1973", "1973 से M4+ भूकंप", "1973 سے M4+ زلزلے"), a["name"]: sa_["count"], b["name"]: sb_["count"]},
                          {"": "M5+", a["name"]: sa_["m5"], b["name"]: sb_["m5"]}, {"": "M6+", a["name"]: sa_["m6"], b["name"]: sb_["m6"]},
                          {"": L("Largest", "सबसे बड़ा", "سب سے بڑا"), a["name"]: sa_["max_mag"], b["name"]: sb_["max_mag"]},
                          {"": "b-value", a["name"]: sa_["b"], b["name"]: sb_["b"]},
                          {"": L("Seismic zone", "भूकंपीय ज़ोन", "زلزلہ زون"), a["name"]: za, b["name"]: zb},
                          {"": L("Energy", "ऊर्जा", "توانائی"), a["name"]: seismo.energy_text(sa_["energy_j"]), b["name"]: seismo.energy_text(sb_["energy_j"])}],
                         hide_index=True, width="stretch")
            ya, yb = Counter(q["time"][:3] + "0s" for q in ra), Counter(q["time"][:3] + "0s" for q in rb)
            pts = [{"decade": d, "n": ya.get(d, 0), "place": a["name"]} for d in sorted(set(ya) | set(yb))] + \
                  [{"decade": d, "n": yb.get(d, 0), "place": b["name"]} for d in sorted(set(ya) | set(yb))]
            st.altair_chart(alt.Chart(alt.Data(values=pts)).mark_bar().encode(x=alt.X("decade:N", title=""), xOffset="place:N",
                            y=alt.Y("n:Q", title=L("Quakes M4+", "भूकंप M4+", "زلزلے M4+")), color=alt.Color("place:N", title="")).properties(height=280),
                            width="stretch")
with tabs[2]:
    daily = snapshot.daily_rows()
    if daily:
        st.line_chart({r["date"]: int(r["quakes_india"] or 0) for r in daily}, x_label=L("Day", "दिन", "دن"), y_label=L("Quakes inside India", "भारत के अंदर भूकंप", "ہندوستان کے اندر زلزلے"),
                      height=260)
        st.dataframe(list(reversed(daily))[:60], hide_index=True, width="stretch")
    else:
        st.info(L("The daily history starts once the GitHub Action has run (see About).", "दैनिक इतिहास GitHub Action चलने के बाद शुरू होगा (परिचय देखें)।",
                  "روزانہ تاریخ GitHub Action چلنے کے بعد شروع ہوگی (تعارف دیکھیں)۔"))
with tabs[3]:
    f = ui.quakes()
    ui.data_banner(f)
    reg = [q for q in f.items if ui.in_india_region(q)]
    s = summary(reg)
    b_note(s)
    c1, c2 = st.columns(2)
    with c1:
        gr_chart(reg, seismo.b_value([q["mag"] for q in reg]))
    with c2:
        by = Counter(q["time"][:10] for q in reg)
        st.bar_chart({d: by[d] for d in sorted(by)}, x_label=L("Day", "दिन", "دن"), y_label=L("Quakes", "भूकंप", "زلزلے"), height=300, color="#F2A93B")
