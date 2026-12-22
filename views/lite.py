from datetime import UTC, datetime, timedelta

import streamlit as st

from aapdaradar import content, geo, ui

t, L = ui.t, ui.L

st.markdown(f"## {t('nav_lite')}")
st.caption(L("Text only, no maps or charts, for slow connections. Most important first.", "सिर्फ़ लिखा हुआ, नक़्शे या चार्ट नहीं, धीमे नेटवर्क के लिए। सबसे ज़रूरी पहले।",
             "صرف تحریر، نقشے یا چارٹ نہیں، سست نیٹ ورک کے لیے۔ سب سے ضروری پہلے۔"))
st.markdown(f"**112** · {L('NDMA', 'NDMA', 'NDMA')} **1078** · {L('State', 'राज्य', 'ریاست')} **1070** · {L('District', 'ज़िला', 'ضلع')} **1077** · {L('Ambulance', 'एम्बुलेंस', 'ایمبولینس')} **108**")
f = ui.quakes()
if f["source"] in ("sample", "snapshot"):
    st.write(t("data_sample") if f["source"] == "sample" else t("data_snapshot", when=""))
state = st.selectbox(t("f_state"), [""] + geo.states(), format_func=lambda s: s or L("All of India", "पूरा भारत", "پورا ہندوستان"), key="lt_state")
st.markdown(f"### {L('Official alerts', 'आधिकारिक चेतावनियाँ', 'سرکاری انتباہات')}")
sa = [e for e in ui.sachet().items if not state or state in (e.get("states") or [])]
order = {"red": 0, "orange": 1, "yellow": 2, None: 3}
for e in sorted(sa, key=lambda e: order.get(e.get("level"), 3))[:15]:
    st.markdown(f"- **{ui.level_name(e.get('level')) or '-'}** · {content.kind_name(e['kind'], ui.lang())}: {e['title']}")
if not sa:
    st.write(t("no_events"))
st.markdown(f"### {L('Earthquakes, last 24 hours', 'भूकंप, पिछले 24 घंटे', 'زلزلے، پچھلے 24 گھنٹے')}")
cut = (datetime.now(UTC) - timedelta(days=1)).isoformat()
rows = [q for q in f.items if q["time"] >= cut and ui.in_india_region(q)]
if state:
    rows = [q for q in rows if geo.locate(q["lat"], q["lon"]).state == state]
for q in sorted(rows, key=lambda q: -q["mag"])[:20]:
    st.markdown(f"- **M {q['mag']:.1f}** · {q['place']} · {ui.local_time(q['time'])}")
if not rows:
    st.write(t("no_events"))
st.markdown(f"### {L('Big disaster alerts', 'बड़ी आपदा चेतावनियाँ', 'بڑے آفات کے انتباہات')}")
for e in [e for e in ui.events().items if e.get("level") in ("red", "orange") and e.get("current")][:10]:
    st.markdown(f"- **{ui.level_name(e['level'])}** · {content.kind_name(e['kind'], ui.lang())}: {e['title']} ({e.get('country') or '-'})")
st.markdown(f"### {L('Earthquake: what to do', 'भूकंप: क्या करें', 'زلزلہ: کیا کریں')}")
for x in content.guide("earthquake")["during"][:3]:
    st.markdown(f"- {ui.tr(x)}")
