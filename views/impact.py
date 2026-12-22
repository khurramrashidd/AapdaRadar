import streamlit as st

from aapdaradar import branding, content, services, sources, ui

t, L = ui.t, ui.L

ui.hero(t("nav_impact"),
        L("What AapdaRadar does for people, and how each part serves the UN Sustainable Development Goals.",
          "आपदा रडार लोगों के लिए क्या करता है, और हर हिस्सा संयुक्त राष्ट्र के सतत विकास लक्ष्यों को कैसे पूरा करता है।",
          "آپدا ریڈار لوگوں کے لیے کیا کرتا ہے، اور ہر حصہ اقوام متحدہ کے پائیدار ترقی کے اہداف کو کیسے پورا کرتا ہے۔"))
i = services.impact(ui.db())
f = ui.quakes()
ui.stats([(L("Earthquakes tracked (30 days)", "ट्रैक किए भूकंप (30 दिन)", "ٹریک کیے زلزلے (30 دن)"), len(f.items)),
          (L("Live alerts", "लाइव चेतावनियाँ", "لائیو انتباہات"), len(ui.events().items) + len(ui.sachet().items)),
          (L("States and UTs covered", "राज्य और केंद्रशासित प्रदेश", "ریاستیں اور مرکزی علاقے"), 36), (L("Safety guides", "सुरक्षा गाइड", "حفاظتی رہنما"), len(content.guides())),
          (L("Members", "सदस्य", "اراکین"), i["members"]), (L("Saved places", "सहेजी जगहें", "محفوظ جگہیں"), i["places"]),
          (L("Family plans", "परिवार योजनाएँ", "خاندانی منصوبے"), i["plans"]), (L("Felt reports", "महसूस रिपोर्ट", "محسوس رپورٹیں"), i["reports"]),
          (L("Quiz badges", "क्विज़ बैज", "کوئز بیج"), i["badges"]), (L("Data sources", "डेटा स्रोत", "ڈیٹا ذرائع"), len(sources.SOURCE_NAMES) - 2)])
GOALS = {
    11: L("Target 11.5 asks to cut deaths and losses from disasters. AapdaRadar puts official alerts, earthquakes, seismic zones and river "
          "outlooks for every state, district and village in one free place, with what to do, in English, Hindi and Urdu.",
          "लक्ष्य 11.5 आपदाओं से मौतें और नुक़सान घटाने को कहता है। आपदा रडार हर राज्य, ज़िले और गाँव के लिए आधिकारिक चेतावनियाँ, भूकंप, भूकंपीय ज़ोन "
          "और नदी का हाल एक मुफ़्त जगह पर, क्या करें के साथ, अंग्रेज़ी, हिंदी और उर्दू में देता है।",
          "ہدف 11.5 آفات سے اموات اور نقصان کم کرنے کو کہتا ہے۔ آپدا ریڈار ہر ریاست، ضلع اور گاؤں کے لیے سرکاری انتباہات، زلزلے، زلزلہ زون اور دریا "
          "کا حال ایک مفت جگہ پر، کیا کریں کے ساتھ، انگریزی، ہندی اور اردو میں دیتا ہے۔"),
    13: L("Target 13.1 asks to strengthen resilience to climate hazards. Heatwave and cold-wave checks against each place's own normal, "
          "heavy rain, cyclones, droughts, wildfires and glacial-lake floods help families and schools prepare early.",
          "लक्ष्य 13.1 जलवायु ख़तरों से बचाव मज़बूत करने को कहता है। हर जगह के अपने सामान्य से लू और शीतलहर की जाँच, भारी बारिश, चक्रवात, सूखा, "
          "जंगल की आग और हिमनद झील बाढ़ से परिवार और स्कूल जल्दी तैयार होते हैं।",
          "ہدف 13.1 موسمیاتی خطرات سے بچاؤ مضبوط کرنے کو کہتا ہے۔ ہر جگہ کے اپنے معمول سے لو اور سرد لہر کی جانچ، تیز بارش، طوفان، خشک سالی، "
          "جنگل کی آگ اور برفانی جھیل کے سیلاب سے خاندان اور اسکول جلد تیار ہوتے ہیں۔"),
    3: L("Target 3.9 is about illness from air pollution and 3.d about early warning for health risks. AapdaRadar gives the National AQI "
         "for any place and heat-stroke advice, and points to Tele-MANAS 14416 after a disaster.",
         "लक्ष्य 3.9 वायु प्रदूषण से बीमारी और 3.d स्वास्थ्य जोखिमों की जल्दी चेतावनी के बारे में है। आपदा रडार किसी भी जगह का राष्ट्रीय AQI और लू से "
         "बचाव की सलाह देता है, और आपदा के बाद टेली-मानस 14416 बताता है।",
         "ہدف 3.9 فضائی آلودگی سے بیماری اور 3.d صحت کے خطرات کی جلد وارننگ کے بارے میں ہے۔ آپدا ریڈار کسی بھی جگہ کا قومی AQI اور لو سے بچاؤ کا "
         "مشورہ دیتا ہے، اور آفت کے بعد ٹیلی مانس 14416 بتاتا ہے۔"),
}
for n, text in GOALS.items():
    info = branding.SDG[n]
    st.markdown(branding.card(f"SDG {n}: {info.get(ui.lang()) or info['en']}", text, color=info["color"]), unsafe_allow_html=True)
st.caption(L("It also supports the Sendai Framework for Disaster Risk Reduction 2015-2030 (understanding risk and early warning for all).",
             "यह आपदा जोखिम न्यूनीकरण के सेंडाई फ़्रेमवर्क 2015-2030 (जोखिम समझना और सबके लिए जल्दी चेतावनी) में भी मदद करता है।",
             "یہ آفات کے خطرے میں کمی کے سینڈائی فریم ورک 2015-2030 (خطرہ سمجھنا اور سب کے لیے جلد وارننگ) میں بھی مدد کرتا ہے۔"))
st.markdown(branding.sdg_badges(ui.lang()), unsafe_allow_html=True)
