import csv
import io
import json
from datetime import UTC, datetime, timedelta

import streamlit as st

from aapdaradar import content, geo, pdf, seismo, ui

t, L = ui.t, ui.L

ui.hero(t("nav_sitrep"),
        L("A printable situation report for India, a state or a district, and the raw data as CSV or GeoJSON for maps and research.",
          "भारत, किसी राज्य या ज़िले के लिए छापने लायक़ स्थिति रिपोर्ट, और नक़्शों व शोध के लिए CSV या GeoJSON में डेटा।",
          "ہندوستان، کسی ریاست یا ضلع کے لیے چھاپنے لائق صورتحال رپورٹ، اور نقشوں و تحقیق کے لیے CSV یا GeoJSON میں ڈیٹا۔"))
f = ui.quakes()
ui.data_banner(f)
c1, c2, c3 = st.columns(3)
state = c1.selectbox(t("f_state"), [""] + geo.states(), format_func=lambda s: s or L("All of India", "पूरा भारत", "پورا ہندوستان"), key="sr_state")
district = c2.selectbox(t("f_district"), [""] + [d["name"] for d in geo.districts(state)], format_func=lambda d: d or t("all"), key="sr_dist", disabled=not state)
days = c3.select_slider(L("Days", "दिन", "دن"), [1, 3, 7, 14, 30], value=7, key="sr_days")
cut = (datetime.now(UTC) - timedelta(days=days)).isoformat()
rows = []
for q in f.items:
    if q["time"] < cut or not ui.in_india_region(q):
        continue
    w = geo.locate(q["lat"], q["lon"])
    if state and w.state != state:
        continue
    if district and w.district != district:
        continue
    if not state and not w.in_india:
        continue
    rows.append({**q, "state": w.state or "", "district": w.district or ""})
where = " › ".join(x for x in (L("India", "भारत", "ہندوستان"), state, district) if x)
sa = [e for e in ui.sachet().items if not state or state in (e.get("states") or [])]
ev = [e for e in ui.events().items if e.get("lat") is not None and e.get("current") and geo.locate(e["lat"], e["lon"]).in_india
      and (not state or geo.locate(e["lat"], e["lon"]).state == state)]
s = seismo.region_stats(rows)
ui.stats([(L("Earthquakes", "भूकंप", "زلزلے"), s["count"]), ("M4+", s["m4"]), (L("Largest", "सबसे बड़ा", "سب سے بڑا"), f"M {s['max_mag']:.1f}" if s["max_mag"] else "-"),
          (L("Official alerts", "आधिकारिक चेतावनियाँ", "سرکاری انتباہات"), len(sa)), (L("Other events", "अन्य घटनाएँ", "دیگر واقعات"), len(ev))])
summary = L(f"{where}, last {days} days: {s['count']} earthquakes inside the area" + (f", the largest M {s['max_mag']:.1f} at {s['max_place']}" if s["max_mag"] else "") +
            f"; {len(sa)} official NDMA SACHET alerts; {len(ev)} GDACS or NASA events.",
            f"{where}, पिछले {days} दिन: क्षेत्र के अंदर {s['count']} भूकंप" + (f", सबसे बड़ा M {s['max_mag']:.1f}, {s['max_place']}" if s["max_mag"] else "") +
            f"; NDMA सचेत की {len(sa)} आधिकारिक चेतावनियाँ; GDACS या NASA की {len(ev)} घटनाएँ।",
            f"{where}، پچھلے {days} دن: علاقے کے اندر {s['count']} زلزلے" + (f"، سب سے بڑا M {s['max_mag']:.1f}، {s['max_place']}" if s["max_mag"] else "") +
            f"؛ NDMA سچیت کے {len(sa)} سرکاری انتباہات؛ GDACS یا NASA کے {len(ev)} واقعات۔")
st.markdown(summary)
sections = [{"heading": L("Summary", "सारांश", "خلاصہ"), "text": summary},
            {"heading": L("Earthquakes", "भूकंप", "زلزلے"), "table": {"header": [t("time"), "M", t("depth"), t("f_district"), t("place")],
             "rows": [[ui.local_time(q["time"]), f"{q['mag']:.1f}", f"{q['depth']:.0f}", q["district"], q["place"]] for q in sorted(rows, key=lambda q: -q["mag"])[:40]],
             "widths": [40, 11, 14, 34, 75]}},
            {"heading": L("Official alerts (NDMA SACHET)", "आधिकारिक चेतावनियाँ (NDMA सचेत)", "سرکاری انتباہات (NDMA سچیت)"),
             "table": {"header": [L("Kind", "प्रकार", "قسم"), t("level"), L("Alert", "चेतावनी", "انتباہ")],
                       "rows": [[content.kind_name(e["kind"], ui.lang()), ui.level_name(e.get("level")), e["title"]] for e in sa[:30]], "widths": [30, 20, 124]}},
            {"heading": L("Other events (GDACS, NASA EONET)", "अन्य घटनाएँ (GDACS, NASA EONET)", "دیگر واقعات (GDACS، NASA EONET)"),
             "table": {"header": [L("Kind", "प्रकार", "قسم"), t("level"), L("Event", "घटना", "واقعہ")],
                       "rows": [[content.kind_name(e["kind"], ui.lang()), ui.level_name(e.get("level")), e["title"]] for e in ev[:30]], "widths": [30, 20, 124]}},
            {"heading": t("sb_help"), "rows": [(h["number"], ui.tr(h["name"])) for h in content.helplines(["112", "1078", "1070", "1077", "ndrf"])]}]
title = L("Situation report", "स्थिति रिपोर्ट", "صورتحال رپورٹ") + f": {where}"
b = pdf.sitrep(title, ui.local_time(datetime.now(UTC).isoformat()) + " · " + L("Data", "डेटा", "ڈیٹا") + ": " + f["source"], sections)
c1, c2, c3 = st.columns(3)
c1.download_button(t("download_pdf"), b, file_name="aapdaradar-situation-report.pdf", mime="application/pdf", icon=":material/picture_as_pdf:")
buf = io.StringIO()
w = csv.writer(buf)
w.writerow(["time_utc", "mag", "mag_type", "depth_km", "lat", "lon", "state", "district", "place", "sources", "url"])
for q in rows:
    w.writerow([q["time"], q["mag"], q["mag_type"], q["depth"], q["lat"], q["lon"], q["state"], q["district"], q["place"], "|".join(q.get("sources") or []), q["url"]])
c2.download_button(t("download_csv"), buf.getvalue(), file_name="aapdaradar-quakes.csv", mime="text/csv", icon=":material/table:")
gj = {"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [q["lon"], q["lat"], q["depth"]]},
                                                 "properties": {k: q[k] for k in ("time", "mag", "place", "state", "district", "url")}} for q in rows]}
c3.download_button("GeoJSON", json.dumps(gj), file_name="aapdaradar-quakes.geojson", mime="application/geo+json", icon=":material/map:")
st.caption(L("Share the map: copy this page's link. Data licences: USGS (public domain), EMSC (CC BY 4.0), GDACS, NASA EONET, NDMA SACHET (public), MET Norway (CC BY 4.0), NASA POWER and GEOS-CF, GEOGLOWS (CC BY 4.0), GeoNames (CC BY 4.0), OpenStreetMap (ODbL).",
             "नक़्शा साझा करें: इस पेज का लिंक कॉपी करें। डेटा लाइसेंस: USGS (सार्वजनिक), EMSC (CC BY 4.0), GDACS, NASA EONET, NDMA सचेत (सार्वजनिक), MET Norway (CC BY 4.0), NASA POWER and GEOS-CF, GEOGLOWS (CC BY 4.0), GeoNames (CC BY 4.0), OpenStreetMap (ODbL)।",
             "نقشہ شیئر کریں: اس صفحے کا لنک کاپی کریں۔ ڈیٹا لائسنس: USGS (عوامی)، EMSC (CC BY 4.0)، GDACS، NASA EONET، NDMA سچیت (عوامی)، MET Norway (CC BY 4.0), NASA POWER and GEOS-CF, GEOGLOWS (CC BY 4.0), GeoNames (CC BY 4.0), OpenStreetMap (ODbL)۔"))
