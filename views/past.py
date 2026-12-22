import altair as alt
import streamlit as st

from aapdaradar import content, geo, ui

t, L = ui.t, ui.L

ui.hero(t("nav_past"),
        L("India's major disasters since 1897, what happened and what we learnt. Figures are approximate, from official reports and "
          "standard references.",
          "1897 से भारत की बड़ी आपदाएँ, क्या हुआ और हमने क्या सीखा। आँकड़े अनुमानित हैं, आधिकारिक रिपोर्टों और मानक स्रोतों से।",
          "1897 سے ہندوستان کی بڑی آفات، کیا ہوا اور ہم نے کیا سیکھا۔ اعداد تخمینی ہیں، سرکاری رپورٹوں اور معیاری حوالوں سے۔"))
rows = content.past()
c1, c2 = st.columns(2)
kinds = sorted({d["kind"] for d in rows})
kind = c1.selectbox(L("Hazard", "ख़तरा", "خطرہ"), [""] + kinds, format_func=lambda k: content.kind_name(k, ui.lang()) if k else t("all"), key="ps_k")
state = c2.selectbox(t("f_state"), [""] + sorted({d["state"] for d in rows}), format_func=lambda s: s or t("all"), key="ps_s")
rows = [d for d in rows if (not kind or d["kind"] == kind) and (not state or d["state"] == state)]
pts = [{"year": d["year"], "kind": content.kind_name(d["kind"], ui.lang()), "name": ui.tr(d["name"])} for d in rows]
if pts:
    st.altair_chart(alt.Chart(alt.Data(values=pts)).mark_circle(size=160, opacity=0.85).encode(
        x=alt.X("year:Q", title=L("Year", "साल", "سال"), scale=alt.Scale(domain=[1890, 2030])), y=alt.Y("kind:N", title=""),
        color=alt.Color("kind:N", legend=None), tooltip=["year:Q", "name:N"]).properties(height=230), width="stretch")
m = ui.base_map((22.5, 82.0), 4)
import folium  # noqa: E402

for d in rows:
    folium.Marker([d["lat"], d["lon"]], tooltip=f"{d['year']} · {ui.tr(d['name'])}", icon=folium.Icon(color="red" if d["kind"] == "earthquake" else "blue",
                  icon="info-sign")).add_to(m)
ui.show_map(m, "ps_map", 420)
for d in reversed(rows):
    zone = geo.zone_at(d["lat"], d["lon"])["zone"] if d["kind"] == "earthquake" else ""
    with st.expander(f"{d['year']} · {ui.tr(d['name'])} · {d['state']}"):
        st.markdown(f"**{content.kind_name(d['kind'], ui.lang())}** · {d['date']} · {d['place']} · {d['strength']}"
                    + (f" · {L('zone', 'ज़ोन', 'زون')} {zone}" if zone else ""))
        st.markdown(f"{L('Deaths', 'मृत्यु', 'اموات')}: {ui.tr(d['deaths'])}")
        ui.note(ui.tr(d["lesson"]))
