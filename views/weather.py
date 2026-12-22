import streamlit as st

from aapdaradar import content, placeview, ui

t, L = ui.t, ui.L

ui.hero(t("nav_weather"),
        L("Next week's heatwave and cold wave by IMD's rules, heavy rain and strong wind, air quality as India's National AQI, and "
          "river flow compared with the last ten years, for any place.",
          "किसी भी जगह के लिए अगले हफ़्ते IMD के नियमों से लू और शीतलहर, भारी बारिश और तेज़ हवा, भारत के राष्ट्रीय AQI में हवा की गुणवत्ता, "
          "और पिछले दस साल से तुलना में नदी का बहाव।",
          "کسی بھی جگہ کے لیے اگلے ہفتے IMD کے اصولوں سے لو اور سرد لہر، تیز بارش اور تیز ہوا، ہندوستان کے قومی AQI میں ہوا کا معیار، "
          "اور پچھلے دس سال کے مقابلے میں دریا کا بہاؤ۔"))
place = ui.place_picker("wx")
if place:
    out = placeview.weather_block(place, "wxpv")
    if out["risks"]:
        st.markdown(f"#### {L('What to do', 'क्या करें', 'کیا کریں')}")
        for k, v in out["risks"]:
            g = content.guide_for(k)
            st.markdown(f"**{placeview.risk_text(k, v)}**")
            if g:
                ui.steps(g["during"][:3], numbered=False)
else:
    ui.note(L("Type a place above to begin.", "शुरू करने के लिए ऊपर जगह लिखें।", "شروع کرنے کے لیے اوپر جگہ لکھیں۔"))
st.markdown(f"#### {L('Official warnings', 'आधिकारिक चेतावनियाँ', 'سرکاری انتباہات')}")
for lid in ("imd", "cwc", "sachet"):
    x = content.link(lid)
    st.markdown(f"- [{x['name']}]({x['url']}): {ui.tr(x['what'])}")
