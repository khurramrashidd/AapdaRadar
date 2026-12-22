import streamlit as st

from aapdaradar import content, ui

t, L = ui.t, ui.L

ui.hero(t("nav_relief"),
        L("How to help after a disaster without making things harder: give safely, volunteer through the right channels, and avoid scams.",
          "आपदा के बाद मदद कैसे करें, बिना मुश्किल बढ़ाए: सुरक्षित दान दें, सही माध्यम से स्वयंसेवा करें, और घोटालों से बचें।",
          "آفت کے بعد مدد کیسے کریں، مشکل بڑھائے بغیر: محفوظ عطیہ دیں، صحیح ذرائع سے رضاکاری کریں، اور دھوکوں سے بچیں۔"))
r = content.relief()
c1, c2 = st.columns(2)
with c1:
    st.markdown(f"#### :material/payments: {L('Give safely', 'सुरक्षित दान', 'محفوظ عطیہ')}")
    ui.steps(r["donate"], numbered=False)
    for x in content.links(["pmnrf", "redcross"]):
        st.link_button(x["name"], x["url"], icon=":material/open_in_new:")
with c2:
    st.markdown(f"#### :material/volunteer_activism: {L('Volunteer', 'स्वयंसेवा', 'رضاکاری')}")
    ui.steps(r["volunteer"], numbered=False)
    for x in content.links(["aapdamitra", "ndrf"]):
        st.link_button(x["name"], x["url"], icon=":material/open_in_new:")
st.markdown(f"#### :material/gpp_bad: {L('Scams after disasters', 'आपदा के बाद घोटाले', 'آفت کے بعد دھوکے')}")
ui.steps(r["scams"], numbered=False)
ui.helplines(["1930", "112"])
x = content.link("cybercrime")
st.link_button(x["name"], x["url"], icon=":material/open_in_new:")
st.markdown(f"#### :material/psychology: {L('After a disaster, minds need care too', 'आपदा के बाद मन की देखभाल भी ज़रूरी', 'آفت کے بعد ذہن کی دیکھ بھال بھی ضروری')}")
ui.note(L("Fear, sleeplessness and sadness after a disaster are common. Talk to someone you trust, keep children in routines, and call "
          "Tele-MANAS on 14416 (free, any time) if it does not ease.",
          "आपदा के बाद डर, नींद न आना और उदासी आम हैं। किसी भरोसेमंद से बात करें, बच्चों की दिनचर्या बनाए रखें, और कम न हो तो टेली-मानस 14416 (मुफ़्त, कभी भी) पर कॉल करें।",
          "آفت کے بعد خوف، نیند نہ آنا اور اداسی عام ہیں۔ کسی بھروسے مند سے بات کریں، بچوں کا معمول برقرار رکھیں، اور کم نہ ہو تو ٹیلی مانس 14416 (مفت، کسی بھی وقت) پر کال کریں۔"))
ui.helplines(["14416"])
