import csv
import io
from collections import Counter
from datetime import date

import altair as alt
import streamlit as st

from aapdaradar import geo, seismo, sources, ui

t, L = ui.t, ui.L

ui.hero(t("nav_history"),
        L("The USGS earthquake catalogue back to 1900 for any place: the biggest quakes, how often they happen, and a map.",
          "किसी भी जगह के लिए 1900 तक का USGS भूकंप कैटलॉग: सबसे बड़े भूकंप, कितनी बार आते हैं, और नक़्शा।",
          "کسی بھی جگہ کے لیے 1900 تک کا USGS زلزلہ کیٹلاگ: سب سے بڑے زلزلے، کتنی بار آتے ہیں، اور نقشہ۔"))
place = ui.place_picker("hist", show_save=False)
c1, c2, c3 = st.columns(3)
radius = c1.select_slider(L("Radius", "दायरा", "دائرہ"), [50, 100, 200, 300, 500, 1000], value=300, key="hi_r", format_func=lambda x: f"{x} km")
minmag = c2.select_slider(t("magnitude"), [4.0, 4.5, 5.0, 5.5, 6.0, 6.5, 7.0], value=5.0, key="hi_m")
since = c3.select_slider(L("Since", "से", "سے"), [1900, 1925, 1950, 1975, 2000], value=1900, key="hi_s")
if place:
    rows = None
    if ui.use_data():
        try:
            rows = sources.history(place["lat"], place["lon"], float(radius), float(minmag), int(since)).items
        except Exception as exc:  # noqa: BLE001
            st.warning(L("The USGS catalogue is not reachable right now.", "USGS कैटलॉग अभी नहीं मिल रहा।", "USGS کیٹلاگ ابھی نہیں مل رہا۔") + f" {str(exc)[:80]}")
    if rows is not None:
        s = seismo.region_stats(rows)
        ui.stats([(L("Quakes", "भूकंप", "زلزلے"), s["count"]), ("M6+", s["m6"]), ("M7+", sum(q["mag"] >= 7 for q in rows)),
                  (L("Largest", "सबसे बड़ा", "سب سے بڑا"), f"M {s['max_mag']:.1f}" if s["max_mag"] else "-")])
        if rows:
            n_years = max(1, date.today().year - since)
            per = len([q for q in rows if q["mag"] >= max(minmag, 6.0)]) / n_years
            if per > 0:
                st.markdown(L(f"On average one quake of M{max(minmag, 6.0):.1f}+ every **{1 / per:.0f} years** within {radius} km (catalogue since {since}).",
                              f"{radius} किमी के अंदर औसतन हर **{1 / per:.0f} साल** में M{max(minmag, 6.0):.1f}+ का एक भूकंप ({since} से कैटलॉग)।",
                              f"{radius} کلومیٹر کے اندر اوسطاً ہر **{1 / per:.0f} سال** میں M{max(minmag, 6.0):.1f}+ کا ایک زلزلہ ({since} سے کیٹلاگ)۔"))
            tabs = st.tabs([L("Biggest", "सबसे बड़े", "سب سے بڑے"), t("map"), L("Through time", "समय के साथ", "وقت کے ساتھ"), t("table")])
            with tabs[0]:
                ui.quake_rows(sorted(rows, key=lambda q: -q["mag"]), 15, extra=lambda q: f"{geo.km(place['lat'], place['lon'], q['lat'], q['lon']):.0f} {t('km')} · {q['time'][:4]}")
            with tabs[1]:
                m = ui.base_map((place["lat"], place["lon"]), 6 if radius <= 300 else 5)
                ui.add_quakes(m, sorted(rows, key=lambda q: q["mag"]))
                ui.add_place(m, place, float(radius))
                ui.show_map(m, "hi_map", 480)
            with tabs[2]:
                pts = [{"year": int(q["time"][:4]), "mag": q["mag"], "place": q["place"]} for q in rows]
                st.altair_chart(alt.Chart(alt.Data(values=pts)).mark_circle(opacity=0.7, color="#0F4784").encode(
                    x=alt.X("year:Q", title=L("Year", "साल", "سال"), scale=alt.Scale(zero=False)), y=alt.Y("mag:Q", title=t("magnitude"), scale=alt.Scale(zero=False)),
                    size=alt.Size("mag:Q", legend=None), tooltip=["year:Q", "mag:Q", "place:N"]).properties(height=320), width="stretch")
                dec = Counter(q["time"][:3] + "0s" for q in rows)
                st.bar_chart({d: dec[d] for d in sorted(dec)}, x_label=L("Decade", "दशक", "دہائی"), y_label=L("Quakes", "भूकंप", "زلزلے"), height=220, color="#F2A93B")
            with tabs[3]:
                buf = io.StringIO()
                w = csv.writer(buf)
                w.writerow(["time_utc", "mag", "depth_km", "lat", "lon", "place", "url"])
                for q in rows:
                    w.writerow([q["time"], q["mag"], q["depth"], q["lat"], q["lon"], q["place"], q["url"]])
                st.dataframe([{t("time"): q["time"][:16], "M": q["mag"], t("depth"): q["depth"], t("place"): q["place"]} for q in rows],
                             hide_index=True, width="stretch", height=420)
                st.download_button(t("download_csv"), buf.getvalue(), file_name="aapdaradar-history.csv", mime="text/csv", icon=":material/table:")
        else:
            st.info(t("no_events"))
else:
    ui.note(L("Choose a place above.", "ऊपर जगह चुनें।", "اوپر جگہ چنیں۔"))
st.page_link(ui.PAGES["past"], label=t("nav_past"), icon=":material/menu_book:")
