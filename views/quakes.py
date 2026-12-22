import csv
import io
from datetime import UTC, datetime, timedelta

import streamlit as st

from aapdaradar import ai, geo, pdf, seismo, sources, ui

t, L = ui.t, ui.L

ui.hero(t("nav_quakes"),
        L("Every earthquake from USGS, EMSC and India's National Center for Seismology, merged without duplicates. Machine learning "
          "finds the hot zones and the most unusual quakes, and explains why.",
          "USGS, EMSC और भारत के राष्ट्रीय भूकंप विज्ञान केंद्र के सभी भूकंप, बिना दोहराव के। मशीन लर्निंग सक्रिय क्षेत्र और सबसे असामान्य भूकंप "
          "ढूँढती है, और कारण बताती है।",
          "USGS، EMSC اور ہندوستان کے قومی مرکز برائے زلزلہ پیمائی کے تمام زلزلے، بغیر دہرائے۔ مشین لرننگ سرگرم علاقے اور سب سے غیر معمولی "
          "زلزلے ڈھونڈتی ہے، اور وجہ بتاتی ہے۔"))
f = ui.quakes()
ui.data_banner(f)
REG = {"india": L("India and neighbours", "भारत और पड़ोस", "ہندوستان اور پڑوس"), "south_asia": L("South Asia", "दक्षिण एशिया", "جنوبی ایشیا"),
       "world": L("World", "दुनिया", "دنیا")}
c1, c2, c3, c4 = st.columns(4)
region = c1.selectbox(L("Region", "क्षेत्र", "خطہ"), list(REG), format_func=REG.get, key="qk_region")
days = c2.select_slider(L("Days", "दिन", "دن"), [1, 3, 7, 14, 30], value=7, key="qk_days")
minmag = c3.select_slider(L("Minimum magnitude", "न्यूनतम परिमाण", "کم از کم شدت"), [2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0], value=2.5 if region != "world" else 4.5,
                          key="qk_mag")
srcs = c4.multiselect(t("source"), ["usgs", "emsc", "ncs"], default=["usgs", "emsc", "ncs"], format_func=sources.SOURCE_NAMES.get, key="qk_src")
cut = (datetime.now(UTC) - timedelta(days=days)).isoformat()
rows = [q for q in f.items if q["time"] >= cut and q["mag"] >= minmag and (set(q.get("sources") or [q["source"]]) & set(srcs) or q["source"] in ("sample", "snapshot"))]
if region == "india":
    rows = [q for q in rows if ui.in_india_region(q)]
elif region == "south_asia":
    rows = [q for q in rows if geo.in_bbox(q["lat"], q["lon"], geo.SOUTH_ASIA_BBOX)]
center, zoom = ((23.0, 82.0), 4) if region != "world" else ((15.0, 60.0), 2)
st_ = seismo.region_stats(rows)
ui.stats([(L("Quakes", "भूकंप", "زلزلے"), st_["count"]), ("M4+", st_["m4"]), ("M5+", st_["m5"]), ("M6+", st_["m6"]),
          (L("Largest", "सबसे बड़ा", "سب سے بڑا"), f"M {st_['max_mag']:.1f}" if st_["max_mag"] else "-"),
          (L("Energy", "ऊर्जा", "توانائی"), seismo.energy_text(st_["energy_j"]) if rows else "-")])

tabs = st.tabs([t("map"), L("List", "सूची", "فہرست"), L("Hot zones (DBSCAN)", "सक्रिय क्षेत्र (DBSCAN)", "سرگرم علاقے (DBSCAN)"),
                L("Unusual quakes (Isolation Forest)", "असामान्य भूकंप (आइसोलेशन फ़ॉरेस्ट)", "غیر معمولی زلزلے (آئسولیشن فاریسٹ)"),
                t("table"), L("Explain and share", "समझें और साझा करें", "سمجھیں اور شیئر کریں")])
with tabs[0]:
    m = ui.base_map(center, zoom)
    ui.add_quakes(m, sorted(rows, key=lambda q: q["mag"]))
    ui.show_map(m, "qk_map", 520)
    ui.depth_legend()
with tabs[1]:
    ui.quake_rows(rows, 60)
with tabs[2]:
    st.caption(L("DBSCAN groups quakes that are close to each other on the globe (haversine distance). Quakes not in any group are 'scattered'.",
                 "DBSCAN पृथ्वी पर पास-पास के भूकंपों को समूह में रखता है (हैवरसाइन दूरी)। किसी समूह में न आने वाले 'बिखरे' हैं।",
                 "DBSCAN زمین پر قریب قریب کے زلزلوں کو گروہ میں رکھتا ہے (ہیورسائن فاصلہ)۔ کسی گروہ میں نہ آنے والے 'بکھرے' ہیں۔"))
    c1, c2 = st.columns(2)
    eps = c1.slider(L("Group distance (km)", "समूह दूरी (किमी)", "گروہ کا فاصلہ (کلومیٹر)"), 25, 400, 150, 25, key="qk_eps")
    mins = c2.slider(L("Smallest group", "सबसे छोटा समूह", "سب سے چھوٹا گروہ"), 3, 20, 5, key="qk_mins")
    labels, zones = ui.zones_for(rows, float(eps), int(mins))
    m = ui.base_map(center, zoom)
    ui.add_quakes(m, rows, labels)
    ui.show_map(m, "qk_zmap", 470)
    if zones:
        st.dataframe([{L("Zone", "क्षेत्र", "علاقہ"): z["name"], L("Quakes", "भूकंप", "زلزلے"): z["count"], L("Largest", "सबसे बड़ा", "سب سے بڑا"): z["max_mag"],
                       L("Share of energy", "ऊर्जा का हिस्सा", "توانائی کا حصہ"): f"{z['energy_share'] * 100:.0f}%", "lat": z["lat"], "lon": z["lon"]} for z in zones],
                     hide_index=True, width="stretch")
        st.caption(L(f"{labels.count(-1)} scattered quakes.", f"{labels.count(-1)} बिखरे भूकंप।", f"{labels.count(-1)} بکھرے زلزلے۔"))
    else:
        st.info(t("no_events"))
with tabs[3]:
    st.caption(L("An Isolation Forest looks at each quake's strength, depth and how far it is from others, and flags the rarest mixes. "
                 "The reasons show which feature made each one stand out.",
                 "आइसोलेशन फ़ॉरेस्ट हर भूकंप की ताक़त, गहराई और दूसरों से दूरी देखता है, और सबसे दुर्लभ मेल चिह्नित करता है। कारण बताते हैं कि कौन सी बात उसे अलग बनाती है।",
                 "آئسولیشن فاریسٹ ہر زلزلے کی طاقت، گہرائی اور دوسروں سے فاصلہ دیکھتا ہے، اور نایاب ترین امتزاج نشان زد کرتا ہے۔ وجوہات بتاتی ہیں کہ کون سی بات اسے الگ بناتی ہے۔"))
    share = st.slider(L("Share to flag (%)", "चिह्नित हिस्सा (%)", "نشان زد حصہ (%)"), 1, 10, 3, key="qk_share") / 100
    odd = ui.unusual_for(rows, share, ui.lang())
    if not odd:
        st.info(L("Need at least 30 quakes. Widen the region or days.", "कम से कम 30 भूकंप चाहिए। क्षेत्र या दिन बढ़ाएँ।", "کم از کم 30 زلزلے چاہئیں۔ خطہ یا دن بڑھائیں۔"))
    for q in odd[:15]:
        ui.quake_rows([q], 1, extra=lambda q: L(f"score {q['anomaly']:.2f}", f"स्कोर {q['anomaly']:.2f}", f"اسکور {q['anomaly']:.2f}"))
        ui.steps(q["reasons"], numbered=False)
with tabs[4]:
    table = [{t("time"): ui.local_time(q["time"]), "M": q["mag"], L("Type", "प्रकार", "قسم"): q["mag_type"], t("depth"): q["depth"],
              t("place"): q["place"], "lat": q["lat"], "lon": q["lon"], t("source"): " · ".join(q.get("sources") or [q["source"]]),
              "id": q["id"]} for q in rows]
    st.dataframe(table, hide_index=True, width="stretch", height=480)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["time_utc", "mag", "mag_type", "depth_km", "lat", "lon", "place", "sources", "id", "url"])
    for q in rows:
        w.writerow([q["time"], q["mag"], q["mag_type"], q["depth"], q["lat"], q["lon"], q["place"], "|".join(q.get("sources") or [q["source"]]), q["id"], q["url"]])
    st.download_button(t("download_csv"), buf.getvalue(), file_name="aapdaradar-quakes.csv", mime="text/csv", icon=":material/table:")
with tabs[5]:
    if not rows:
        st.info(t("no_events"))
    else:
        biggest = sorted(rows, key=lambda q: -q["mag"])[:40]
        i = st.selectbox(L("Earthquake", "भूकंप", "زلزلہ"), range(len(biggest)), key="qk_pick",
                         format_func=lambda j: f"{ui.quake_title(biggest[j])} · {ui.local_time(biggest[j]['time'])}")
        q = biggest[i]
        if st.button(t("explain"), type="primary", icon=":material/auto_awesome:", key="qk_explain"):
            with st.spinner(t("thinking")):
                st.session_state.qk_answer = (q["id"], ai.explain_quake(q, ui.lang(), allow_cloud=ui.ai_gate()))
        if st.session_state.get("qk_answer") and st.session_state.qk_answer[0] == q["id"]:
            ui.show_answer(st.session_state.qk_answer[1], "qk")
        if q.get("url"):
            st.link_button(L("Source page", "स्रोत पेज", "ماخذ صفحہ"), q["url"], icon=":material/open_in_new:")
        w = geo.locate(q["lat"], q["lon"])
        lines = [ui.local_time(q["time"]) + f" · {t('depth')} {q['depth']:.0f} {t('km')}",
                 L(f"May be felt up to about {seismo.felt_radius_km(q['mag'], q['depth'])} km away", f"लगभग {seismo.felt_radius_km(q['mag'], q['depth'])} किमी दूर तक महसूस हो सकता है",
                   f"تقریباً {seismo.felt_radius_km(q['mag'], q['depth'])} کلومیٹر دور تک محسوس ہو سکتا ہے")]
        if w.in_india:
            lines.append(L(f"{w.district}, {w.state} · seismic zone {geo.zone_at(q['lat'], q['lon'])['zone']}", f"{w.district}, {w.state} · भूकंपीय ज़ोन {geo.zone_at(q['lat'], q['lon'])['zone']}",
                           f"{w.district}، {w.state} · زلزلہ زون {geo.zone_at(q['lat'], q['lon'])['zone']}"))
        lines.append(L("Follow NCS and your district for official updates.", "आधिकारिक जानकारी के लिए NCS और अपने ज़िले को देखें।", "سرکاری معلومات کے لیے NCS اور اپنے ضلع کو دیکھیں۔"))
        card = pdf.alert_card(L("Earthquake", "भूकंप", "زلزلہ"), ui.quake_title(q), lines, "red" if q["mag"] >= 6 else "orange" if q["mag"] >= 5 else "yellow",
                              "AapdaRadar · aapdaradar.streamlit.app")
        c1, c2 = st.columns(2)
        c1.download_button(t("download_pdf"), card, file_name=f"aapdaradar-quake-{q['id'].replace(':', '-')}.pdf", mime="application/pdf",
                           icon=":material/picture_as_pdf:", key="qk_pdf")
        png = pdf.to_png(card)
        if png:
            c2.download_button(t("download_png"), png, file_name=f"aapdaradar-quake-{q['id'].replace(':', '-')}.png", mime="image/png",
                               icon=":material/image:", key="qk_png")
            st.image(png, width=520)
        if q["mag"] >= 4.5:
            st.page_link(ui.PAGES["aftershocks"], label=t("nav_aftershocks"), icon=":material/ssid_chart:")
