from datetime import UTC, datetime, timedelta

import streamlit as st

from aapdaradar import ai, geo, ui

t, L = ui.t, ui.L

ui.hero(L("India's live disaster radar", "भारत का लाइव आपदा रडार", "ہندوستان کا لائیو آفات ریڈار"),
        L("Earthquakes from USGS, EMSC and India's NCS, disaster alerts from GDACS, NASA and NDMA SACHET, and heat, air and river "
          "outlooks for any village. Explained in plain words, with what to do.",
          "USGS, EMSC और भारत के NCS से भूकंप, GDACS, NASA और NDMA सचेत से आपदा चेतावनियाँ, और किसी भी गाँव के लिए गर्मी, हवा और नदी का हाल। "
          "आसान शब्दों में, क्या करें के साथ।",
          "USGS، EMSC اور ہندوستان کے NCS سے زلزلے، GDACS، NASA اور NDMA سچیت سے آفات کے انتباہات، اور کسی بھی گاؤں کے لیے گرمی، ہوا اور دریا کا حال۔ "
          "آسان الفاظ میں، کیا کریں کے ساتھ۔"))

f = ui.quakes()
ui.data_banner(f)
now = datetime.now(UTC)
q = f.items
day = (now - timedelta(days=1)).isoformat()
week = (now - timedelta(days=7)).isoformat()
region = [x for x in q if ui.in_india_region(x)]
india = [x for x in region if geo.locate(x["lat"], x["lon"]).in_india]
ev = ui.events().items
sa = ui.sachet().items
alerts = [e for e in ev if e.get("level") in ("red", "orange") and e.get("current")]
ui.stats([(L("Quakes in India, 24 h", "भारत में भूकंप, 24 घंटे", "ہندوستان میں زلزلے، 24 گھنٹے"), sum(1 for x in india if x["time"] >= day)),
          (L("India and neighbours, 7 days", "भारत और पड़ोस, 7 दिन", "ہندوستان اور پڑوس، 7 دن"), sum(1 for x in region if x["time"] >= week)),
          (L("World M5+, 7 days", "दुनिया M5+, 7 दिन", "دنیا M5+، 7 دن"), sum(1 for x in q if x["time"] >= week and x["mag"] >= 5)),
          (L("Red and orange alerts", "लाल और नारंगी चेतावनियाँ", "سرخ اور نارنجی انتباہات"), len(alerts)),
          (L("NDMA SACHET alerts", "NDMA सचेत चेतावनियाँ", "NDMA سچیت انتباہات"), len(sa))])

c1, c2 = st.columns([3, 2])
with c1:
    m = ui.base_map((23.0, 82.0), 4)
    ui.add_quakes(m, sorted([x for x in region if x["time"] >= week], key=lambda x: x["mag"]))
    ui.add_events(m, [e for e in ev if e.get("lat") is not None and geo.in_bbox(e["lat"], e["lon"], geo.SOUTH_ASIA_BBOX)])
    ui.show_map(m, "home_map", 470)
    ui.depth_legend()
with c2:
    st.markdown(f"#### {L('Latest near India', 'भारत के पास ताज़ा', 'ہندوستان کے قریب تازہ')}")
    ui.quake_rows(region, 8)
    st.page_link(ui.PAGES["quakes"], label=t("nav_quakes"), icon=":material/vibration:")

st.markdown(f"#### {L('Official alerts in India now', 'भारत में अभी आधिकारिक चेतावनियाँ', 'ہندوستان میں ابھی سرکاری انتباہات')}")
ui.event_cards(sorted(sa, key=lambda e: e.get("start", ""), reverse=True), 5)
big = [e for e in alerts if e.get("country") == "India" or (e.get("lat") is not None and geo.in_bbox(e["lat"], e["lon"], geo.SOUTH_ASIA_BBOX))]
if big:
    st.markdown(f"#### {L('Big alerts in the region', 'क्षेत्र में बड़ी चेतावनियाँ', 'خطے میں بڑے انتباہات')}")
    ui.event_cards(big, 5)
st.page_link(ui.PAGES["alerts"], label=t("nav_alerts"), icon=":material/warning:")

cols = st.columns(4)
for col, (key, icon) in zip(cols, (("near", "my_location"), ("india", "map"), ("weather", "thermostat"), ("safety", "health_and_safety")), strict=True):
    with col:
        st.page_link(ui.PAGES[key], label=t(f"nav_{key}"), icon=f":material/{icon}:")

st.markdown(f"#### {L('Ask about any disaster', 'किसी भी आपदा के बारे में पूछें', 'کسی بھی آفت کے بارے میں پوچھیں')}")
with st.form("home_ask"):
    qn = st.text_area(L("Your question", "आपका सवाल", "آپ کا سوال"), max_chars=600, height=80, key="home_q",
                      placeholder=L("What should I do in a flood? Is Delhi in a high earthquake zone?", "बाढ़ में क्या करें? क्या दिल्ली ज़्यादा भूकंप वाले ज़ोन में है?",
                                    "سیلاب میں کیا کریں؟ کیا دہلی زیادہ زلزلے والے زون میں ہے؟"))
    go = st.form_submit_button(L("Ask", "पूछें", "پوچھیں"), type="primary", icon=":material/forum:")
if go and qn.strip():
    with st.spinner(t("thinking")):
        st.session_state.home_answer = ai.ask(qn, ui.lang(), allow_cloud=ui.ai_gate())
if st.session_state.get("home_answer"):
    ui.show_answer(st.session_state.home_answer, "home")
