import streamlit as st

from aapdaradar import ai, content, geo, pdf, ui

t, L = ui.t, ui.L

ui.hero(t("nav_alerts"),
        L("Cyclones, floods, droughts, volcanoes, wildfires and storms from GDACS (UN and European Commission) and NASA EONET, and "
          "India's official alerts from NDMA SACHET (IMD, CWC, INCOIS and state authorities).",
          "GDACS (संयुक्त राष्ट्र और यूरोपीय आयोग) और NASA EONET से चक्रवात, बाढ़, सूखा, ज्वालामुखी, जंगल की आग और तूफ़ान, और NDMA सचेत से "
          "भारत की आधिकारिक चेतावनियाँ (IMD, CWC, INCOIS और राज्य प्राधिकरण)।",
          "GDACS (اقوام متحدہ اور یورپی کمیشن) اور NASA EONET سے طوفان، سیلاب، خشک سالی، آتش فشاں، جنگل کی آگ اور آندھیاں، اور NDMA سچیت سے "
          "ہندوستان کے سرکاری انتباہات (IMD، CWC، INCOIS اور ریاستی ادارے)۔"))
ev = ui.events()
sa = ui.sachet()
ui.data_banner(ev)
tabs = st.tabs([L("India (official, SACHET)", "भारत (आधिकारिक, सचेत)", "ہندوستان (سرکاری، سچیت)"), L("World alerts", "दुनिया की चेतावनियाँ", "دنیا کے انتباہات"),
                t("map"), L("Explain and share", "समझें और साझा करें", "سمجھیں اور شیئر کریں")])
with tabs[0]:
    ui.data_banner(sa)
    rows = sa.items
    c1, c2 = st.columns(2)
    kinds = sorted({e["kind"] for e in rows})
    kind = c1.selectbox(L("Hazard", "ख़तरा", "خطرہ"), [""] + kinds, format_func=lambda k: content.kind_name(k, ui.lang()) if k else t("all"), key="al_kind")
    state = c2.selectbox(t("f_state"), [""] + geo.states(), format_func=lambda s: s or t("all"), key="al_state")
    rows = [e for e in rows if (not kind or e["kind"] == kind) and (not state or state in (e.get("states") or []) or state.lower() in e["title"].lower())]
    ui.event_cards(sorted(rows, key=lambda e: e.get("start", ""), reverse=True), 60)
    st.link_button("SACHET (NDMA)", "https://sachet.ndma.gov.in", icon=":material/open_in_new:")
with tabs[1]:
    rows = ev.items
    c1, c2, c3 = st.columns(3)
    kinds = sorted({e["kind"] for e in rows})
    kind = c1.selectbox(L("Hazard", "ख़तरा", "خطرہ"), [""] + kinds, format_func=lambda k: content.kind_name(k, ui.lang()) if k else t("all"), key="al_wkind")
    lv = c2.multiselect(t("level"), ["red", "orange", "green"], default=["red", "orange", "green"], format_func=ui.level_name, key="al_lv")
    where = c3.selectbox(L("Where", "कहाँ", "کہاں"), ["all", "india", "south_asia"], key="al_where",
                         format_func=lambda w: {"all": t("all"), "india": L("India", "भारत", "ہندوستان"), "south_asia": L("South Asia", "दक्षिण एशिया", "جنوبی ایشیا")}[w])
    rows = [e for e in rows if (not kind or e["kind"] == kind) and (e.get("level") in lv or not e.get("level"))]
    if where == "india":
        rows = [e for e in rows if e.get("country") == "India" or (e.get("lat") is not None and geo.locate(e["lat"], e["lon"]).in_india)]
    elif where == "south_asia":
        rows = [e for e in rows if e.get("lat") is not None and geo.in_bbox(e["lat"], e["lon"], geo.SOUTH_ASIA_BBOX)]
    order = {"red": 0, "orange": 1, "yellow": 2, "green": 3, None: 4}
    rows = sorted(sorted(rows, key=lambda e: e.get("start", ""), reverse=True), key=lambda e: order.get(e.get("level"), 4))
    ui.event_cards(rows, 80)
with tabs[2]:
    m = ui.base_map((15.0, 70.0), 2)
    ui.add_events(m, [e for e in ev.items if e.get("current")])
    ui.show_map(m, "al_map", 520)
with tabs[3]:
    allrows = [e for e in ev.items if e.get("current")] + sa.items
    if not allrows:
        st.info(t("no_events"))
    else:
        i = st.selectbox(L("Alert", "चेतावनी", "انتباہ"), range(len(allrows)), key="al_pick",
                         format_func=lambda j: f"{content.kind_name(allrows[j]['kind'], ui.lang())}: {allrows[j]['title'][:90]}")
        e = allrows[i]
        if st.button(t("explain"), type="primary", icon=":material/auto_awesome:", key="al_explain"):
            with st.spinner(t("thinking")):
                st.session_state.al_answer = (e["id"], ai.explain_event(e, ui.lang(), allow_cloud=ui.ai_gate()))
        if st.session_state.get("al_answer") and st.session_state.al_answer[0] == e["id"]:
            ui.show_answer(st.session_state.al_answer[1], "al")
        g = content.guide_for(e["kind"])
        if g:
            ui.guide_block(g, ("during", "after"))
        lines = [x for x in (e.get("severity"), e.get("country"), ui.local_time(e["start"]) if e.get("start") else "") if x]
        if g:
            lines.append(content.tr(g["during"][0], ui.lang()))
        card = pdf.alert_card(content.kind_name(e["kind"], ui.lang()), e["title"][:90], lines, e.get("level"), "AapdaRadar · aapdaradar.streamlit.app")
        c1, c2 = st.columns(2)
        c1.download_button(t("download_pdf"), card, file_name="aapdaradar-alert.pdf", mime="application/pdf", icon=":material/picture_as_pdf:", key="al_pdf")
        png = pdf.to_png(card)
        if png:
            c2.download_button(t("download_png"), png, file_name="aapdaradar-alert.png", mime="image/png", icon=":material/image:", key="al_png")
