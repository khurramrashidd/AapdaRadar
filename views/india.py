from collections import Counter

import streamlit as st

from aapdaradar import content, geo, placeview, sources, ui

t, L = ui.t, ui.L

ui.hero(t("nav_india"),
        L("Start with all of India, then pick a state, a district and your village or town. Each level shows earthquakes, official "
          "alerts, past disasters and, for a district or village, next week's weather, air and river outlook.",
          "पूरे भारत से शुरू करें, फिर राज्य, ज़िला और अपना गाँव या क़स्बा चुनें। हर स्तर पर भूकंप, आधिकारिक चेतावनियाँ, पिछली आपदाएँ, और ज़िले या "
          "गाँव के लिए अगले हफ़्ते का मौसम, हवा और नदी का हाल।",
          "پورے ہندوستان سے شروع کریں، پھر ریاست، ضلع اور اپنا گاؤں یا قصبہ چنیں۔ ہر سطح پر زلزلے، سرکاری انتباہات، پچھلی آفات، اور ضلع یا "
          "گاؤں کے لیے اگلے ہفتے کا موسم، ہوا اور دریا کا حال۔"))
f = ui.quakes()
ui.data_banner(f)
q30 = f.items
located = [(q, geo.locate(q["lat"], q["lon"])) for q in q30 if ui.in_india_region(q)]
inside = [(q, w) for q, w in located if w.in_india]
sa = ui.sachet().items
ev = [e for e in ui.events().items if e.get("lat") is not None and e.get("current")]
ev_loc = [(e, geo.locate(e["lat"], e["lon"])) for e in ev if geo.in_bbox(e["lat"], e["lon"], geo.INDIA_BBOX)]

c1, c2, c3 = st.columns(3)
states = geo.states()
state = c1.selectbox(t("f_state"), [""] + states, format_func=lambda s: s or L("All of India", "पूरा भारत", "پورا ہندوستان"), key="in_state")
dists = [d["name"] for d in geo.districts(state)] if state else []
district = c2.selectbox(t("f_district"), [""] + dists, format_func=lambda d: d or L("All districts", "सभी ज़िले", "تمام اضلاع"), key="in_district",
                        disabled=not state)
crumb = " › ".join(x for x in (L("India", "भारत", "ہندوستان"), state, district) if x)
st.markdown(f'<div class="ar-crumb"><b>{ui.esc(crumb)}</b></div>', unsafe_allow_html=True)


def colour(n: int, top: int) -> str:
    if n == 0:
        return "#EEF2F7"
    x = n / max(top, 1)
    return "#FDE7C8" if x < 0.2 else "#F9C37A" if x < 0.45 else "#F2A93B" if x < 0.7 else "#E0752D" if x < 0.9 else "#C62828"


def choropleth(gj: dict, counts: Counter, field: str, center, zoom, key: str, quakes: list[dict]) -> None:
    import folium

    top = max(counts.values(), default=0)
    m = ui.base_map(center, zoom, india_outline=False)
    folium.GeoJson(gj, style_function=lambda ft: {"fillColor": colour(counts.get(ft["properties"][field], 0), top), "color": "#0F4784", "weight": 0.7,
                                                   "fillOpacity": 0.75},
                   tooltip=folium.GeoJsonTooltip(fields=[field], aliases=[""])).add_to(m)
    ui.add_quakes(m, quakes)
    ui.show_map(m, key, 520)


if not state:
    counts = Counter(w.state for _, w in inside)
    sa_counts = Counter(s for e in sa for s in (e.get("states") or []))
    choropleth(geo.states_geojson(), counts, "state", (22.5, 82.0), 4, "in_map_india", [q for q, _ in inside])
    st.caption(L("Colour: number of earthquakes inside each state in the last 30 days.", "रंग: पिछले 30 दिनों में हर राज्य के अंदर भूकंपों की संख्या।",
                 "رنگ: پچھلے 30 دنوں میں ہر ریاست کے اندر زلزلوں کی تعداد۔"))
    table = []
    for s in states:
        qs = [q for q, w in inside if w.state == s]
        table.append({t("f_state"): s, L("Quakes (30 days)", "भूकंप (30 दिन)", "زلزلے (30 دن)"): len(qs),
                      L("Largest", "सबसे बड़ा", "سب سے بڑا"): max((q["mag"] for q in qs), default=None),
                      L("SACHET alerts", "सचेत चेतावनियाँ", "سچیت انتباہات"): sa_counts.get(s, 0),
                      L("GDACS / EONET events", "GDACS / EONET घटनाएँ", "GDACS / EONET واقعات"): sum(1 for _, w in ev_loc if w.state == s),
                      L("Past major disasters", "पिछली बड़ी आपदाएँ", "پچھلی بڑی آفات"): len(content.past(state=s))})
    st.dataframe(sorted(table, key=lambda r: -list(r.values())[1]), hide_index=True, width="stretch", height=420)
elif not district:
    info = geo.state_info(state)
    sq = [q for q, w in inside if w.state == state]
    counts = Counter(w.district for q, w in inside if w.state == state)
    b = info["bbox"]
    span = max(b[2] - b[0], b[3] - b[1])
    zoom = 7 if span < 2.5 else 6 if span < 6 else 5
    choropleth(geo.state_districts_geojson(state), counts, "district", (info["lat"], info["lon"]), zoom, f"in_map_{state}",
               [q for q in q30 if geo.in_bbox(q["lat"], q["lon"], (b[0] - 1, b[1] - 1, b[2] + 1, b[3] + 1))])
    ui.stats([(L("Quakes inside, 30 days", "अंदर भूकंप, 30 दिन", "اندر زلزلے، 30 دن"), len(sq)),
              (L("Largest", "सबसे बड़ा", "سب سے بڑا"), f"M {max(q['mag'] for q in sq):.1f}" if sq else "-"),
              (L("Districts", "ज़िले", "اضلاع"), len(dists)), (L("Area", "क्षेत्रफल", "رقبہ"), f"{info.get('area_km2', 0):,} km²")])
    tabs = st.tabs([L("Alerts", "चेतावनियाँ", "انتباہات"), L("Earthquakes", "भूकंप", "زلزلے"), L("Seismic zones", "भूकंपीय ज़ोन", "زلزلہ زون"),
                    L("Past disasters", "पिछली आपदाएँ", "پچھلی آفات")])
    with tabs[0]:
        rows = [e for e in sa if state in (e.get("states") or [])] + [e for e, w in ev_loc if w.state == state]
        ui.event_cards(rows, 30)
    with tabs[1]:
        ui.quake_rows(sq, 30, extra=lambda q: geo.locate(q["lat"], q["lon"]).district or "")
    with tabs[2]:
        towns = [x for x in geo.zones()["towns"] if x["state"] == state]
        if towns:
            st.dataframe([{L("Town", "शहर", "شہر"): x["town"], L("Zone", "ज़ोन", "زون"): x["zone"], L("Meaning", "मतलब", "مطلب"): ui.tr(geo.zones()["zones"][x["zone"]])}
                          for x in sorted(towns, key=lambda x: x["town"])], hide_index=True, width="stretch")
        st.caption(ui.tr(geo.zones()["note"]))
    with tabs[3]:
        rows = content.past(state=state)
        for d in rows:
            st.markdown(f"**{d['year']} · {ui.tr(d['name'])}** · {d['strength']}  \n{ui.tr(d['lesson'])}")
        if not rows:
            st.caption(L("None listed for this state; see the national list.", "इस राज्य के लिए कुछ सूचीबद्ध नहीं; राष्ट्रीय सूची देखें।", "اس ریاست کے لیے کچھ درج نہیں؛ قومی فہرست دیکھیں۔"))
            st.page_link(ui.PAGES["past"], label=t("nav_past"), icon=":material/menu_book:")
else:
    d = geo.district_info(state, district)
    st.markdown(f"#### {L('Village or town in', 'गाँव या क़स्बा', 'گاؤں یا قصبہ')} {district}")
    village = st.text_input(L("Village or town (leave empty for the whole district)", "गाँव या क़स्बा (पूरे ज़िले के लिए ख़ाली छोड़ें)", "گاؤں یا قصبہ (پورے ضلع کے لیے خالی چھوڑیں)"),
                            key="in_village", max_chars=80)
    place = {"name": f"{district}, {state}", "lat": d["lat"], "lon": d["lon"], "state": state, "district": district, "in_india": True}
    if village.strip():
        hits = None
        if ui.use_data():
            try:
                hits = sources.geocode(village, 20, india_only=True)
            except Exception:  # noqa: BLE001
                st.warning(t("place_down"))
        if hits is not None:
            mine = [h for h in hits if geo.in_district(h["lat"], h["lon"], state, district)] or [h for h in hits if geo.in_state(h["lat"], h["lon"], state)]
            if mine:
                i = st.selectbox(t("place_pick"), range(len(mine)), format_func=lambda j: ui.place_label(mine[j]), key="in_vpick")
                h = mine[i]
                w = geo.locate(h["lat"], h["lon"])
                place = {"name": f"{h['name']}, {w.district or district}", "lat": h["lat"], "lon": h["lon"], "state": w.state, "district": w.district,
                         "in_india": True}
            else:
                st.info(L("Not found in this district. Try a nearby bigger village or the tehsil name.", "इस ज़िले में नहीं मिला। पास का बड़ा गाँव या तहसील का नाम लिखें।",
                          "اس ضلع میں نہیں ملا۔ قریب کا بڑا گاؤں یا تحصیل کا نام لکھیں۔"))
    st.markdown(f'<div class="ar-crumb"><b>{ui.esc(place["name"])}</b> · {place["lat"]:.3f}, {place["lon"]:.3f}</div>', unsafe_allow_html=True)
    if st.button(t("place_keep"), key="in_keep", icon=":material/bookmark_add:"):
        ui.save_place(place)
    placeview.render(place, "inpv", radius_km=200)
