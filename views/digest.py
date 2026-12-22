from collections import Counter
from datetime import UTC, datetime, timedelta

import streamlit as st

from aapdaradar import content, geo, pdf, seismo, ui

t, L = ui.t, ui.L

ui.hero(t("nav_digest"),
        L("Everything that happened in the last 24 hours, in India and the world, on one page you can print or share.",
          "पिछले 24 घंटों में भारत और दुनिया में जो हुआ, एक पेज पर, जिसे आप छाप या साझा कर सकते हैं।",
          "پچھلے 24 گھنٹوں میں ہندوستان اور دنیا میں جو ہوا، ایک صفحے پر، جسے آپ چھاپ یا شیئر کر سکتے ہیں۔"))
f = ui.quakes()
ui.data_banner(f)
now = datetime.now(UTC)
hours = st.segmented_control(L("Period", "अवधि", "مدت"), [24, 72, 168], key="dg_h", required=True, default=24,
                             format_func=lambda h: L(f"{h // 24} day" + ("s" if h > 24 else ""), f"{h // 24} दिन", f"{h // 24} دن"))
cut = (now - timedelta(hours=hours)).isoformat()
rows = [q for q in f.items if q["time"] >= cut]
india = [q for q in rows if geo.locate(q["lat"], q["lon"]).in_india]
near = [q for q in rows if ui.in_india_region(q) and q not in india]
world = [q for q in rows if q["mag"] >= 5]
ev = [e for e in ui.events().items if e.get("current") and e.get("level") in ("red", "orange")]
sa = [s for s in ui.sachet().items if s.get("start", "") >= cut or not s.get("start")]

big_i = max(india, key=lambda q: q["mag"], default=None)
big_w = max(rows, key=lambda q: q["mag"], default=None)
states = Counter(geo.locate(q["lat"], q["lon"]).state for q in india)
lines = [
    L(f"{len(india)} earthquakes inside India", f"भारत के अंदर {len(india)} भूकंप", f"ہندوستان کے اندر {len(india)} زلزلے")
    + (L(f"; the biggest M {big_i['mag']:.1f} at {big_i['place']}", f"; सबसे बड़ा M {big_i['mag']:.1f}, {big_i['place']}", f"؛ سب سے بڑا M {big_i['mag']:.1f}، {big_i['place']}") if big_i else "") + ".",
    L(f"{len(near)} more in the neighbouring region (Nepal, Tibet, Myanmar, Afghanistan, the Andaman Sea).",
      f"पड़ोसी क्षेत्र (नेपाल, तिब्बत, म्यांमार, अफ़ग़ानिस्तान, अंडमान सागर) में {len(near)} और।",
      f"پڑوسی خطے (نیپال، تبت، میانمار، افغانستان، بحیرہ انڈمان) میں {len(near)} اور۔"),
    L(f"{len(world)} earthquakes of M5 or more worldwide", f"दुनिया भर में M5 या ज़्यादा के {len(world)} भूकंप", f"دنیا بھر میں M5 یا زیادہ کے {len(world)} زلزلے")
    + (L(f"; the largest M {big_w['mag']:.1f} at {big_w['place']}", f"; सबसे बड़ा M {big_w['mag']:.1f}, {big_w['place']}", f"؛ سب سے بڑا M {big_w['mag']:.1f}، {big_w['place']}") if big_w else "") + ".",
    L(f"{len(ev)} red or orange disaster alerts are active (GDACS).", f"{len(ev)} लाल या नारंगी आपदा चेतावनियाँ चालू हैं (GDACS)।", f"{len(ev)} سرخ یا نارنجی آفات کے انتباہات فعال ہیں (GDACS)۔"),
    L(f"{len(sa)} official alerts from NDMA SACHET.", f"NDMA सचेत से {len(sa)} आधिकारिक चेतावनियाँ।", f"NDMA سچیت سے {len(sa)} سرکاری انتباہات۔"),
]
ui.steps(lines, numbered=False)
if states:
    st.markdown(" ".join(ui.pill(f"{s}: {n}") for s, n in states.most_common(12) if s), unsafe_allow_html=True)

c1, c2 = st.columns(2)
with c1:
    st.markdown(f"#### {L('Earthquakes in and near India', 'भारत में और पास भूकंप', 'ہندوستان میں اور قریب زلزلے')}")
    ui.quake_rows(sorted(india + near, key=lambda q: -q["mag"]), 12)
with c2:
    st.markdown(f"#### {L('Alerts', 'चेतावनियाँ', 'انتباہات')}")
    ui.event_cards(sa[:6] + ev[:8], 14)

sections = [{"heading": L("Summary", "सारांश", "خلاصہ"), "text": "\n".join(lines)},
            {"heading": L("Earthquakes in and near India", "भारत में और पास भूकंप", "ہندوستان میں اور قریب زلزلے"),
             "table": {"header": [t("time"), "M", t("depth"), t("place")],
                       "rows": [[ui.local_time(q["time"]), f"{q['mag']:.1f}", f"{q['depth']:.0f}", q["place"]] for q in sorted(india + near, key=lambda q: -q["mag"])[:30]],
                       "widths": [44, 12, 16, 102]}},
            {"heading": L("Alerts", "चेतावनियाँ", "انتباہات"),
             "table": {"header": [L("Kind", "प्रकार", "قسم"), t("level"), L("What", "क्या", "کیا")],
                       "rows": [[content.kind_name(e["kind"], ui.lang()), ui.level_name(e.get("level")), e["title"]] for e in (sa + ev)[:30]],
                       "widths": [34, 22, 118]}}]
title = L("AapdaRadar daily digest", "आपदा रडार दैनिक सार", "آپدا ریڈار روزانہ خلاصہ")
b = pdf.sitrep(title, ui.local_time(now.isoformat()) + " · " + f["source"], sections)
c1, c2 = st.columns(2)
c1.download_button(t("download_pdf"), b, file_name=f"aapdaradar-digest-{now:%Y%m%d}.pdf", mime="application/pdf", icon=":material/picture_as_pdf:")
card = pdf.alert_card(title, lines[0], lines[1:4], "orange" if ev else None, "AapdaRadar · aapdaradar.streamlit.app · " + ui.local_time(now.isoformat()))
png = pdf.to_png(card)
if png:
    c2.download_button(t("download_png"), png, file_name=f"aapdaradar-digest-{now:%Y%m%d}.png", mime="image/png", icon=":material/image:")
st.caption(L(f"Energy released inside India in this period: {seismo.energy_text(sum(seismo.energy_j(q['mag']) for q in india))}.",
             f"इस अवधि में भारत के अंदर निकली ऊर्जा: {seismo.energy_text(sum(seismo.energy_j(q['mag']) for q in india))}।",
             f"اس مدت میں ہندوستان کے اندر نکلی توانائی: {seismo.energy_text(sum(seismo.energy_j(q['mag']) for q in india))}۔"))
