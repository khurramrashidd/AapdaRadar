from datetime import UTC, datetime, timedelta

import streamlit as st

from aapdaradar import content, seismo, ui

t, L = ui.t, ui.L

ui.hero(t("nav_tsunami"),
        L("Large undersea earthquakes that can cause tsunamis, from USGS flags and GDACS. Only INCOIS (the Indian Tsunami Early "
          "Warning Centre) issues tsunami warnings for India: follow it and your district.",
          "बड़े समुद्री भूकंप जो सुनामी ला सकते हैं, USGS के निशान और GDACS से। भारत के लिए सुनामी चेतावनी सिर्फ़ INCOIS (भारतीय सुनामी पूर्व "
          "चेतावनी केंद्र) देता है: उसे और अपने ज़िले को मानें।",
          "بڑے زیر سمندر زلزلے جو سونامی لا سکتے ہیں، USGS کے نشان اور GDACS سے۔ ہندوستان کے لیے سونامی وارننگ صرف INCOIS (ہندوستانی سونامی پیشگی "
          "وارننگ مرکز) دیتا ہے: اسے اور اپنے ضلع کو مانیں۔"))
st.link_button("INCOIS tsunami warning", "https://incois.gov.in", icon=":material/open_in_new:", type="primary")
f = ui.quakes()
ui.data_banner(f)
cut = (datetime.now(UTC) - timedelta(days=30)).isoformat()
rows = [q for q in f.items if q["time"] >= cut and seismo.tsunami_risk(q) != "none"]
indian_ocean = [q for q in rows if -15 <= q["lat"] <= 30 and 40 <= q["lon"] <= 110]
ui.stats([(L("Checked quakes, 30 days", "जाँचे गए भूकंप, 30 दिन", "جانچے گئے زلزلے، 30 دن"), len(rows)),
          (L("In the Indian Ocean", "हिंद महासागर में", "بحر ہند میں"), len(indian_ocean))])
st.caption(L("'Tsunami check' marks a quake big and shallow enough under the sea to check for a tsunami. It is not a warning: most such quakes cause none.",
             "'सुनामी जाँच' उस भूकंप पर लगता है जो समुद्र के नीचे इतना बड़ा और उथला हो कि सुनामी की जाँच हो। यह चेतावनी नहीं: ज़्यादातर ऐसे भूकंपों से सुनामी नहीं आती।",
             "'سونامی جانچ' اس زلزلے پر لگتا ہے جو سمندر کے نیچے اتنا بڑا اور اتھلا ہو کہ سونامی کی جانچ ہو۔ یہ وارننگ نہیں: زیادہ تر ایسے زلزلوں سے سونامی نہیں آتی۔"))
c1, c2 = st.columns([3, 2])
with c1:
    m = ui.base_map((5.0, 85.0), 3)
    ui.add_quakes(m, rows)
    ui.show_map(m, "ts_map", 430)
with c2:
    ui.quake_rows(sorted(rows, key=lambda q: q["time"], reverse=True), 12)
gd = [e for e in ui.events().items if e["kind"] == "earthquake" and e["source"] == "gdacs" and e.get("level") in ("orange", "red")]
if gd:
    st.markdown(f"#### {L('GDACS earthquake alerts', 'GDACS भूकंप चेतावनियाँ', 'GDACS زلزلہ انتباہات')}")
    ui.event_cards(gd, 10)
st.markdown(f"#### {ui.tr(content.guide('tsunami')['title'])}")
ui.guide_block(content.guide("tsunami"))
past = content.past(kind="tsunami")
if past:
    d = past[0]
    st.info(f"{d['year']} · {ui.tr(d['name'])}: {ui.tr(d['deaths'])}. {ui.tr(d['lesson'])}")
