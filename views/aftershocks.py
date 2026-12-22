from datetime import UTC, datetime

import altair as alt
import streamlit as st

from aapdaradar import geo, seismo, sources, ui

t, L = ui.t, ui.L

ui.hero(t("nav_aftershocks"),
        L("After a strong earthquake, smaller ones follow for days to weeks. This uses the Reasenberg and Jones model, updated with the "
          "aftershocks seen so far, to give the chance of more in the next day, week and month. Nobody can predict a specific earthquake.",
          "तेज़ भूकंप के बाद दिनों से हफ़्तों तक छोटे झटके आते हैं। यह Reasenberg और Jones मॉडल से, अब तक आए झटकों के साथ अपडेट करके, अगले दिन, "
          "हफ़्ते और महीने में और झटकों की संभावना देता है। कोई भी किसी ख़ास भूकंप की भविष्यवाणी नहीं कर सकता।",
          "تیز زلزلے کے بعد دنوں سے ہفتوں تک چھوٹے جھٹکے آتے ہیں۔ یہ Reasenberg اور Jones ماڈل سے، اب تک آئے جھٹکوں کے ساتھ اپ ڈیٹ کر کے، اگلے دن، "
          "ہفتے اور مہینے میں مزید جھٹکوں کا امکان دیتا ہے۔ کوئی بھی کسی خاص زلزلے کی پیشگوئی نہیں کر سکتا۔"))
f = ui.quakes()
ui.data_banner(f)
mains = sorted([q for q in f.items if q["mag"] >= 4.5], key=lambda q: (not ui.in_india_region(q), -q["mag"]))
if not mains:
    st.info(L("No quake of M4.5 or more in the last 30 days.", "पिछले 30 दिनों में M4.5 या उससे बड़ा कोई भूकंप नहीं।", "پچھلے 30 دنوں میں M4.5 یا اس سے بڑا کوئی زلزلہ نہیں۔"))
    st.stop()
i = st.selectbox(L("Mainshock", "मुख्य भूकंप", "مرکزی زلزلہ"), range(min(len(mains), 60)), key="as_pick",
                 format_func=lambda j: f"{ui.quake_title(mains[j])} · {ui.local_time(mains[j]['time'])}")
main = mains[i]
fc = seismo.aftershock_forecast(main, f.items)
ui.stats([(L("Aftershock zone", "आफ़्टरशॉक क्षेत्र", "آفٹر شاک علاقہ"), f"{fc['zone_km']} {t('km')}"), (L("Seen so far", "अब तक", "اب تک"), fc["seen"]),
          (L("Days since", "बीते दिन", "گزرے دن"), f"{fc['days_since']:.1f}"), ("a / b / p / c", f"{fc['params']['a']} / {fc['params']['b']} / {fc['params']['p']} / {fc['params']['c']}")])

rows = []
for r in fc["rows"]:
    label = L(f"M{r['mag']:.1f} or bigger", f"M{r['mag']:.1f} या बड़ा", f"M{r['mag']:.1f} یا بڑا")
    rows.append({L("Aftershock", "आफ़्टरशॉक", "آفٹر شاک"): label, L("Next 24 hours", "अगले 24 घंटे", "اگلے 24 گھنٹے"): f"{r['day'] * 100:.0f}%",
                 L("Next 7 days", "अगले 7 दिन", "اگلے 7 دن"): f"{r['week'] * 100:.0f}%", L("Next 30 days", "अगले 30 दिन", "اگلے 30 دن"): f"{r['month'] * 100:.0f}%",
                 L("Expected number (30 days)", "अपेक्षित संख्या (30 दिन)", "متوقع تعداد (30 دن)"): r["n_month"]})
st.dataframe(rows, hide_index=True, width="stretch")
big = next((r for r in fc["rows"] if abs(r["mag"] - main["mag"]) < 0.05), None)
if big:
    st.markdown(L(f"There is about a **{big['week'] * 100:.1f}%** chance of a quake as big as this one (or bigger) nearby in the next week.",
                  f"अगले हफ़्ते पास में इतने ही बड़े (या बड़े) भूकंप की लगभग **{big['week'] * 100:.1f}%** संभावना है।",
                  f"اگلے ہفتے قریب میں اتنے ہی بڑے (یا بڑے) زلزلے کا تقریباً **{big['week'] * 100:.1f}%** امکان ہے۔"))
st.caption(L(f"Model: Reasenberg and Jones (1989), generic a = -1.67, b = 0.91, p = 1.08, c = 0.05; a-value updated from {fc['used']} aftershocks of M{fc['mmin']:.1f}+.",
             f"मॉडल: Reasenberg और Jones (1989), सामान्य a = -1.67, b = 0.91, p = 1.08, c = 0.05; M{fc['mmin']:.1f}+ के {fc['used']} झटकों से a अपडेट।",
             f"ماڈل: Reasenberg اور Jones (1989)، عمومی a = -1.67، b = 0.91، p = 1.08، c = 0.05؛ M{fc['mmin']:.1f}+ کے {fc['used']} جھٹکوں سے a اپ ڈیٹ۔"))

c1, c2 = st.columns(2)
with c1:
    m = ui.base_map((main["lat"], main["lon"]), 7)
    ui.add_quakes(m, fc["aftershocks"])
    ui.add_quakes(m, [main], highlight={main["id"]})
    import folium

    folium.Circle([main["lat"], main["lon"]], radius=fc["zone_km"] * 1000, color="#C62828", weight=1, fill=False, dash_array="6").add_to(m)
    ui.show_map(m, "as_map", 420)
with c2:
    mt = sources.parse_time(main["time"])
    pts = []
    for n, q in enumerate(fc["aftershocks"], 1):
        pts.append({"days": (sources.parse_time(q["time"]) - mt).total_seconds() / 86400, "count": n, "kind": L("Seen", "देखे गए", "دیکھے گئے")})
    days_now = max((datetime.now(UTC) - mt).total_seconds() / 86400, 0.05)
    prm = fc["params"]
    for k in range(1, 41):
        d = days_now * k / 40
        pts.append({"days": d, "count": seismo.expected(main["mag"], fc["mmin"], 0, d, prm), "kind": L("Model", "मॉडल", "ماڈل")})
    if pts:
        ch = alt.Chart(alt.Data(values=pts)).mark_line(point=False).encode(
            x=alt.X("days:Q", title=L("Days after the mainshock", "मुख्य भूकंप के बाद दिन", "مرکزی زلزلے کے بعد دن")),
            y=alt.Y("count:Q", title=L(f"Aftershocks M{fc['mmin']:.1f}+ (total)", f"आफ़्टरशॉक M{fc['mmin']:.1f}+ (कुल)", f"آفٹر شاکس M{fc['mmin']:.1f}+ (کل)")),
            color=alt.Color("kind:N", title=""), strokeDash=alt.StrokeDash("kind:N", legend=None)).properties(height=400)
        st.altair_chart(ch, width="stretch")
ui.quake_rows(list(reversed(fc["aftershocks"])), 15, extra=lambda q: f"{geo.km(q['lat'], q['lon'], main['lat'], main['lon']):.0f} {t('km')}")
ui.note(L("Stay out of damaged buildings: strong aftershocks can bring down what the mainshock weakened.", "क्षतिग्रस्त इमारतों से दूर रहें: तेज़ आफ़्टरशॉक कमज़ोर हुई इमारतें गिरा सकते हैं।",
          "متاثرہ عمارتوں سے دور رہیں: تیز آفٹر شاکس کمزور ہوئی عمارتیں گرا سکتے ہیں۔"))
