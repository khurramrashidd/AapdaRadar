"""One place, everything about it: seismic zone, quakes felt there, alerts nearby, next week's heat, cold, rain and wind,
air quality and river flood outlook, with charts and a plain summary. Used by Near me, the India drill-down and Heat, air
and rivers."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import streamlit as st

from . import ai, branding, content, geo, hazards, seismo, sources, ui

HEAT_COL = {"none": "#2E7D32", "hot": "#F9A825", "heatwave": "#EF6C00", "severe": "#C62828"}
COLD_COL = {"none": None, "cold": "#64B5F6", "coldwave": "#1E88E5", "severe": "#0D47A1"}


def _heat_name(level: str) -> str:
    L = ui.L
    return {"none": L("Normal", "सामान्य", "معمول"), "hot": L("Hot", "गर्म", "گرم"), "heatwave": L("Heatwave", "लू", "لو"),
            "severe": L("Severe heatwave", "भीषण लू", "شدید لو")}[level]


def _cold_name(level: str) -> str:
    L = ui.L
    return {"none": "", "cold": L("Cold", "ठंड", "سردی"), "coldwave": L("Cold wave", "शीतलहर", "سرد لہر"),
            "severe": L("Severe cold wave", "भीषण शीतलहर", "شدید سرد لہر")}[level]


def risk_text(kind: str, level: str) -> str:
    L = ui.L
    names = {"heat": {"heatwave": L("Heatwave", "लू", "لو"), "severe": L("Severe heatwave", "भीषण लू", "شدید لو")},
             "cold": {"coldwave": L("Cold wave", "शीतलहर", "سرد لہر"), "severe": L("Severe cold wave", "भीषण शीतलहर", "شدید سرد لہر")},
             "rain": {"heavy": L("Heavy rain", "भारी बारिश", "تیز بارش"), "very_heavy": L("Very heavy rain", "बहुत भारी बारिश", "بہت تیز بارش"),
                      "extreme": L("Extremely heavy rain", "अत्यधिक भारी बारिश", "انتہائی تیز بارش")},
             "wind": {"gale": L("Gale-force gusts", "आँधी जैसे झोंके", "آندھی جیسے جھونکے"), "cyclonic": L("Cyclone-force gusts", "चक्रवाती झोंके", "طوفانی جھونکے")},
             "air": {"poor": L("Poor air", "ख़राब हवा", "خراب ہوا"), "very_poor": L("Very poor air", "बहुत ख़राब हवा", "بہت خراب ہوا"),
                     "severe": L("Severe air pollution", "गंभीर वायु प्रदूषण", "شدید فضائی آلودگی")},
             "river": {"high": L("River higher than usual", "नदी सामान्य से ऊँची", "دریا معمول سے اونچا"),
                       "very_high": L("River very high", "नदी बहुत ऊँची", "دریا بہت اونچا"),
                       "extreme": L("River above its 10-year high", "नदी 10 साल के सबसे ऊँचे स्तर से ऊपर", "دریا 10 سال کی بلند ترین سطح سے اوپر")}}
    return names.get(kind, {}).get(level, f"{kind}: {level}")


def weather_block(place: dict, key: str) -> dict:
    """Next week's weather risks with IMD criteria, air quality and the river. Returns what was found."""
    L, t = ui.L, ui.t
    out = {"days": [], "air": {}, "river": {}, "risks": []}
    try:
        fc = sources.forecast(place["lat"], place["lon"])
    except Exception:  # noqa: BLE001
        st.warning(L("Weather forecast is not reachable right now.", "मौसम पूर्वानुमान अभी नहीं मिल रहा।", "موسم کی پیشگوئی ابھی نہیں مل رہی۔"))
        fc = None
    if fc:
        try:
            past = sources.normals(place["lat"], place["lon"])
        except Exception:  # noqa: BLE001
            past = None
        terr_default = hazards.terrain_for(fc.get("elevation"))
        terr = st.segmented_control(L("This place is in the", "यह जगह है", "یہ جگہ ہے"), ["plains", "coast", "hills"], default=terr_default,
                                    key=f"{key}_terrain", required=True,
                                    format_func=lambda x: {"plains": L("Plains", "मैदान", "میدان"), "coast": L("Coast", "तट", "ساحل"),
                                                           "hills": L("Hills", "पहाड़", "پہاڑ")}[x])
        days = hazards.heat_days(fc, past, terr)
        out["days"] = days
        cur = fc.get("current") or {}
        if cur:
            ui.stats([(L("Now", "अभी", "ابھی"), f"{cur.get('temperature_2m', '-')} °C"),
                      (L("Feels like", "महसूस", "محسوس"), f"{cur.get('apparent_temperature', '-')} °C"),
                      (L("Humidity", "नमी", "نمی"), f"{cur.get('relative_humidity_2m', '-')}%"),
                      (L("Wind", "हवा", "ہوا"), f"{cur.get('wind_speed_10m', '-')} km/h"),
                      (L("Height above sea", "समुद्र तल से ऊँचाई", "سطح سمندر سے اونچائی"), f"{fc.get('elevation', '-')} m")])
        cols = st.columns(len(days) or 1)
        for c, d in zip(cols, days, strict=False):
            col = HEAT_COL[d["heat"]] if d["heat"] != "none" else (COLD_COL[d["cold"]] or branding.BRAND["primary"])
            lvl = _heat_name(d["heat"]) if d["heat"] != "none" else (_cold_name(d["cold"]) or _heat_name("none"))
            norm = f"{L('normal', 'सामान्य', 'معمول')} {d['normal_max']:.0f}°" if d["normal_max"] is not None else ""
            c.markdown(f'<div class="ar-day" style="--c:{col}"><div class="d">{d["date"][5:]}</div><div class="t">{d["tmax"]:.0f}° / {d["tmin"]:.0f}°</div>'
                       f'<div class="n">{ui.esc(lvl)}</div><div class="n">{ui.esc(norm)}</div>'
                       f'<div class="n">{(d["rain"] or 0):.0f} mm · {(d["gust"] or 0):.0f} km/h</div></div>', unsafe_allow_html=True)
        st.caption(L("Heatwave and cold wave use IMD's rules, against this place's normal from 10 years of NASA POWER data. Today covers the hours still to come; gusts are estimated from the wind speed.",
                     "लू और शीतलहर IMD के नियमों से, इस जगह के 10 साल के NASA POWER डेटा से निकले सामान्य के मुक़ाबले।",
                     "لو اور سرد لہر IMD کے اصولوں سے، اس جگہ کے 10 سال کے NASA POWER ڈیٹا سے نکلے معمول کے مقابلے۔"))
    try:
        aq = hazards.aqi(sources.air(place["lat"], place["lon"]))
        out["air"] = aq
    except Exception:  # noqa: BLE001
        aq = None
        st.caption(L("Air quality is not reachable right now.", "हवा की गुणवत्ता अभी नहीं मिल रही।", "ہوا کا معیار ابھی نہیں مل رہا۔"))
    try:
        rv = hazards.river_outlook(sources.river(place["lat"], place["lon"]))
        out["river"] = rv
    except Exception:  # noqa: BLE001
        rv = None
        st.caption(L("River data is not reachable right now.", "नदी का डेटा अभी नहीं मिल रहा।", "دریا کا ڈیٹا ابھی نہیں مل رہا۔"))
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"**{L('Air quality (National AQI, from PM2.5 and PM10)', 'हवा की गुणवत्ता (राष्ट्रीय AQI, PM2.5 और PM10 से)', 'ہوا کا معیار (قومی AQI، PM2.5 اور PM10 سے)')}**")
        if aq and aq["days"]:
            band = {"good": L("Good", "अच्छी", "اچھی"), "satisfactory": L("Satisfactory", "संतोषजनक", "تسلی بخش"), "moderate": L("Moderate", "मध्यम", "درمیانی"),
                    "poor": L("Poor", "ख़राब", "خراب"), "very_poor": L("Very poor", "बहुत ख़राब", "بہت خراب"), "severe": L("Severe", "गंभीर", "شدید")}
            st.markdown("".join(f'<div class="ar-alert" style="--c:{hazards.AQI_COLORS[d["band"]]}"><h4><span class="lv">{d["aqi"]}</span>'
                                f'{ui.esc(d["date"][5:])} · {ui.esc(band[d["band"]])}</h4><p>PM2.5 {d["pm2_5"]} · PM10 {d["pm10"]} µg/m³ · {d["main"]}</p></div>'
                                for d in aq["days"][:4]), unsafe_allow_html=True)
            st.caption(L("Estimated from model data (NASA GEOS-CF), not a CPCB station.", "मॉडल डेटा (NASA GEOS-CF) से अनुमान, CPCB स्टेशन नहीं।",
                         "ماڈل ڈیٹا (NASA GEOS-CF) سے اندازہ، CPCB اسٹیشن نہیں۔"))
        else:
            st.caption(t("no_events"))
    with c2:
        st.markdown(f"**{L('River flow (GEOGLOWS)', 'नदी का बहाव (GEOGLOWS)', 'دریا کا بہاؤ (GEOGLOWS)')}**")
        if rv and rv["level"] != "none":
            st.line_chart({s["date"]: s["q"] for s in rv["series"]}, x_label=L("Day", "दिन", "دن"), y_label="m³/s", height=200)
            msg = {"normal": L("Within the usual range for this season.", "इस मौसम की सामान्य सीमा में।", "اس موسم کی معمول کی حد میں۔"),
                   "high": risk_text("river", "high"), "very_high": risk_text("river", "very_high"), "extreme": risk_text("river", "extreme")}[rv["level"]]
            st.markdown(f"{msg} " + L(f"Peak in the coming two weeks: {rv['peak']['q']:.0f} m³/s ({rv['peak']['date']}); seasonal median {rv['median']:.0f}.",
                                      f"अगले दो हफ़्तों में शिखर: {rv['peak']['q']:.0f} m³/s ({rv['peak']['date']}); मौसमी माध्यिका {rv['median']:.0f}।",
                                      f"اگلے دو ہفتوں میں چوٹی: {rv['peak']['q']:.0f} m³/s ({rv['peak']['date']})؛ موسمی وسطانیہ {rv['median']:.0f}۔"))
            st.caption(L("Model river discharge at the nearest modelled river; follow CWC and your district for flood warnings.",
                         "सबसे पास की मॉडल नदी का बहाव; बाढ़ चेतावनी के लिए CWC और अपने ज़िले को देखें।", "قریب ترین ماڈل دریا کا بہاؤ؛ سیلاب کی وارننگ کے لیے CWC اور اپنے ضلع کو دیکھیں۔"))
        else:
            st.caption(L("No modelled river near this place.", "इस जगह के पास कोई मॉडल नदी नहीं।", "اس جگہ کے قریب کوئی ماڈل دریا نہیں۔"))
    out["risks"] = hazards.place_risks(out["days"], out["air"], out["river"])
    return out


def quake_block(place: dict, radius_km: float = 300, key: str = "pv") -> list[dict]:
    """Quakes that may have been felt at the place in the last 30 days, strongest estimated shaking first."""
    L, t = ui.L, ui.t
    f = ui.quakes()
    near = [q for q in f.items if geo.km(place["lat"], place["lon"], q["lat"], q["lon"]) <= radius_km]
    felt = seismo.shaking_at(place["lat"], place["lon"], f.items, 2.0)
    st.markdown(f"**{L('Earthquakes that may have been felt here (30 days)', 'भूकंप जो यहाँ महसूस हुए हो सकते हैं (30 दिन)', 'زلزلے جو یہاں محسوس ہوئے ہو سکتے ہیں (30 دن)')}**")
    if felt:
        ui.quake_rows(felt, 8, extra=lambda q: f"{q['dist_km']} {t('km')} {q['dir']} · {seismo.mmi_label(q['mmi_est'], ui.lang())}")
    else:
        st.caption(L("None strong enough to be felt here.", "कोई भी इतना तेज़ नहीं कि यहाँ महसूस हो।", "کوئی بھی اتنا تیز نہیں کہ یہاں محسوس ہو۔"))
    st.caption(L("Shaking is estimated with the Allen, Wald and Worden (2012) intensity equation; soft soil can make it stronger.",
                 "झटके Allen, Wald और Worden (2012) के समीकरण से अनुमानित; नरम मिट्टी पर ज़्यादा हो सकते हैं।",
                 "جھٹکے Allen، Wald اور Worden (2012) کی مساوات سے اندازاً؛ نرم مٹی پر زیادہ ہو سکتے ہیں۔"))
    return near


def zone_block(place: dict) -> dict | None:
    L = ui.L
    if not place.get("in_india"):
        return None
    z = geo.zone_at(place["lat"], place["lon"])
    zinfo = z["info"]
    color = {"II": "#2E7D32", "III": "#F9A825", "IV": "#EF6C00", "V": "#C62828"}[z["zone"]]
    extra = L(f" A town within 120 km is in Zone {z['nearby_higher']}; near a boundary, the higher zone applies.",
              f" 120 किमी के अंदर एक शहर ज़ोन {z['nearby_higher']} में है; सीमा के पास ऊँचा ज़ोन लागू होता है।",
              f" 120 کلومیٹر کے اندر ایک شہر زون {z['nearby_higher']} میں ہے؛ حد کے پاس اونچا زون لاگو ہوتا ہے۔") if z["nearby_higher"] else ""
    town, dist, factor = z["town"], z["km"], zinfo["factor"]
    body = L(f"Nearest town on the BIS list: {town} ({dist} km). Zone factor {factor}.", f"BIS सूची का सबसे पास का शहर: {town} ({dist} किमी)। ज़ोन फ़ैक्टर {factor}।",
             f"BIS فہرست کا قریبی شہر: {town} ({dist} کلومیٹر)۔ زون فیکٹر {factor}۔") + extra
    head = L("Zone", "ज़ोन", "زون") + " " + z["zone"]
    st.markdown(f'<div class="ar-alert" style="--c:{color}"><h4><span class="lv">{ui.esc(head)}</span>{ui.esc(ui.tr(zinfo))}</h4>'
                f'<p>{ui.esc(body)}</p></div>', unsafe_allow_html=True)
    st.caption(ui.tr(geo.zones()["note"]))
    return z


def alerts_near(place: dict, radius_km: float = 500) -> list[dict]:
    ev = [e for e in ui.events().items if e.get("lat") is not None and e.get("current")
          and geo.km(place["lat"], place["lon"], e["lat"], e["lon"]) <= radius_km]
    sa = [s for s in ui.sachet().items if place.get("state") and (place["state"] in (s.get("states") or [])
          or (place.get("district") and place["district"].lower() in s["title"].lower()))]
    return sa + ev


def render(place: dict, key: str, radius_km: float = 300, show_map: bool = True) -> None:
    """The full place view."""
    L, t = ui.L, ui.t
    tabs = st.tabs([L("Summary", "सारांश", "خلاصہ"), L("Earthquakes", "भूकंप", "زلزلے"), L("Weather, air and river", "मौसम, हवा और नदी", "موسم، ہوا اور دریا"),
                    L("Alerts nearby", "पास की चेतावनियाँ", "قریب کے انتباہات")])
    with tabs[1]:
        z = zone_block(place)
        near = quake_block(place, radius_km, key)
        if show_map:
            m = ui.base_map((place["lat"], place["lon"]), 7 if radius_km <= 300 else 5)
            ui.add_quakes(m, near)
            ui.add_place(m, place, radius_km)
            ui.show_map(m, f"{key}_map", 420)
    with tabs[2]:
        wx = weather_block(place, key)
    with tabs[3]:
        al = alerts_near(place)
        ui.event_cards(al, 20)
        g = content.guide_for(al[0]["kind"]) if al else None
        if g:
            ui.guide_block(g, ("during",))
    with tabs[0]:
        ui.stats([(L("Quakes within 300 km (30 days)", "300 किमी के अंदर भूकंप (30 दिन)", "300 کلومیٹر کے اندر زلزلے (30 دن)"), len(near)),
                  (L("Largest", "सबसे बड़ा", "سب سے بڑا"), f"M {max(q['mag'] for q in near):.1f}" if near else "-"),
                  (L("Seismic zone", "भूकंपीय ज़ोन", "زلزلہ زون"), z["zone"] if z else "-"),
                  (L("Alerts nearby", "पास की चेतावनियाँ", "قریب کے انتباہات"), len(al))])
        if wx["risks"]:
            st.markdown("".join(f'<div class="ar-alert" style="--c:#EF6C00"><h4>{ui.esc(risk_text(k, v))}</h4></div>' for k, v in wx["risks"]),
                        unsafe_allow_html=True)
        else:
            st.success(L("No heat, cold, rain, wind, air or river warning signs for the next days.", "अगले दिनों के लिए गर्मी, ठंड, बारिश, हवा, प्रदूषण या नदी का कोई ख़तरा नहीं दिखता।",
                         "اگلے دنوں کے لیے گرمی، سردی، بارش، ہوا، آلودگی یا دریا کا کوئی خطرہ نہیں دکھتا۔"))
        if st.button(L("Explain this place's risks", "इस जगह के ख़तरे समझाएँ", "اس جگہ کے خطرات سمجھائیں"), key=f"{key}_explain", icon=":material/auto_awesome:"):
            with st.spinner(t("thinking")):
                st.session_state[f"{key}_ans"] = (place["name"], ai.explain_place(place["name"], wx["risks"], z, len(near), ui.lang(), allow_cloud=ui.ai_gate()))
        ans = st.session_state.get(f"{key}_ans")
        if ans and ans[0] == place["name"]:
            ui.show_answer(ans[1], key)
        for k, _ in wx["risks"][:2]:
            g = content.guide_for(k)
            if g:
                st.markdown(f"**{ui.tr(g['title'])}**")
                ui.steps(g["during"][:3], numbered=False)
    st.caption(L(f"Checked {datetime.now(UTC) + timedelta(hours=5, minutes=30):%d %b %Y %H:%M} IST.", f"{datetime.now(UTC) + timedelta(hours=5, minutes=30):%d %b %Y %H:%M} IST पर जाँचा।",
                 f"{datetime.now(UTC) + timedelta(hours=5, minutes=30):%d %b %Y %H:%M} IST پر جانچا۔"))
