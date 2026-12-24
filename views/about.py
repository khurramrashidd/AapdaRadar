import streamlit as st

from aapdaradar import APP_FULL, APP_VERSION, AUTHOR, COMPANY, OLD_REPO, REPO_URL, SISTER_APPS, branding, content, geo, ui

t, L = ui.t, ui.L

ui.hero(t("nav_about"),
        L(f"{APP_FULL} is a free product of {COMPANY['name']}: {COMPANY['tagline']}.", f"{APP_FULL} {COMPANY['name']} का एक मुफ़्त उत्पाद है: {COMPANY['tagline']}।",
          f"{APP_FULL} {COMPANY['name']} کی ایک مفت پیشکش ہے: {COMPANY['tagline']}۔"))
st.markdown(f"#### {L('Where the data comes from', 'डेटा कहाँ से आता है', 'ڈیٹا کہاں سے آتا ہے')}")
SRC = [("USGS", "https://earthquake.usgs.gov", L("World earthquakes, felt reports, alerts; catalogue since 1900 (public domain)", "दुनिया के भूकंप, महसूस रिपोर्ट, अलर्ट; 1900 से कैटलॉग (सार्वजनिक)", "دنیا کے زلزلے، محسوس رپورٹیں، الرٹ؛ 1900 سے کیٹلاگ (عوامی)")),
       ("EMSC SeismicPortal", "https://www.seismicportal.eu", L("Earthquakes from many agencies (CC BY 4.0)", "कई एजेंसियों के भूकंप (CC BY 4.0)", "کئی اداروں کے زلزلے (CC BY 4.0)")),
       ("NCS India", "https://seismo.gov.in", L("India's official earthquake list (read from its public page; no API)", "भारत की आधिकारिक भूकंप सूची (सार्वजनिक पेज से; API नहीं)", "ہندوستان کی سرکاری زلزلہ فہرست (عوامی صفحے سے؛ API نہیں)")),
       ("GDACS", "https://www.gdacs.org", L("UN and European Commission alerts for cyclones, floods, droughts, volcanoes, wildfires and quakes", "चक्रवात, बाढ़, सूखा, ज्वालामुखी, आग और भूकंप की UN और यूरोपीय आयोग चेतावनियाँ", "طوفان، سیلاب، خشک سالی، آتش فشاں، آگ اور زلزلوں کے UN اور یورپی کمیشن انتباہات")),
       ("NASA EONET", "https://eonet.gsfc.nasa.gov", L("Natural events seen from space", "अंतरिक्ष से दिखी प्राकृतिक घटनाएँ", "خلا سے دکھے قدرتی واقعات")),
       ("NDMA SACHET", "https://sachet.ndma.gov.in", L("India's official alerts (CAP feed)", "भारत की आधिकारिक चेतावनियाँ (CAP फ़ीड)", "ہندوستان کے سرکاری انتباہات (CAP فیڈ)")),
       ("MET Norway", "https://api.met.no", L("7-day forecast (CC BY 4.0)", "7 दिन का पूर्वानुमान (CC BY 4.0)", "7 دن کی پیشگوئی (CC BY 4.0)")),
       ("NASA POWER", "https://power.larc.nasa.gov", L("Past weather, for the 10-year normals", "पिछला मौसम, 10 साल के सामान्य के लिए", "پچھلا موسم، 10 سال کے معمول کے لیے")),
       ("NASA GEOS-CF", "https://gmao.gsfc.nasa.gov/gmao-products/geos-cf/", L("Air quality forecast (research model)", "हवा का पूर्वानुमान (शोध मॉडल)", "ہوا کی پیشگوئی (تحقیقی ماڈل)")),
       ("GEOGLOWS ECMWF", "https://geoglows.ecmwf.int", L("River flow: 15-day forecast and history (CC BY 4.0)", "नदी बहाव: 15 दिन का पूर्वानुमान और इतिहास (CC BY 4.0)", "دریا کا بہاؤ: 15 دن کی پیشگوئی اور تاریخ (CC BY 4.0)")),
       ("GeoNames", "https://www.geonames.org", L("Place search (CC BY 4.0)", "जगह खोज (CC BY 4.0)", "جگہ کی تلاش (CC BY 4.0)")),
       ("OpenStreetMap", "https://www.openstreetmap.org/copyright", L("Map and search for small places, © OpenStreetMap contributors (ODbL)", "नक़्शा और छोटी जगहों की खोज, © OpenStreetMap contributors (ODbL)", "نقشہ اور چھوٹی جگہوں کی تلاش، © OpenStreetMap contributors (ODbL)")),
       ("DataMeet", "https://projects.datameet.org/maps/", L("India's state and district boundaries, official outline (CC BY 2.5 India)", "भारत की राज्य और ज़िला सीमाएँ, आधिकारिक रूपरेखा (CC BY 2.5 India)", "ہندوستان کی ریاستی اور ضلعی حدود، سرکاری خاکہ (CC BY 2.5 India)"))]
for name, url, what in SRC:
    st.markdown(f"- [{name}]({url}): {what}")
st.caption(ui.tr(geo.zones()["note"]))

st.markdown(f"#### {L('The science and machine learning', 'विज्ञान और मशीन लर्निंग', 'سائنس اور مشین لرننگ')}")
ui.steps([L("Hot zones: DBSCAN clustering on great-circle (haversine) distances.", "सक्रिय क्षेत्र: पृथ्वी की दूरी (हैवरसाइन) पर DBSCAN क्लस्टरिंग।", "سرگرم علاقے: زمینی فاصلے (ہیورسائن) پر DBSCAN کلسٹرنگ۔"),
          L("Unusual quakes: Isolation Forest on strength, depth and remoteness, with a reason for each from a perturbation test.", "असामान्य भूकंप: ताक़त, गहराई और दूरी पर आइसोलेशन फ़ॉरेस्ट, हर एक का कारण।", "غیر معمولی زلزلے: طاقت، گہرائی اور دوری پر آئسولیشن فاریسٹ، ہر ایک کی وجہ۔"),
          L("Aftershocks: Reasenberg and Jones (1989) with the a-value updated from the aftershocks seen.", "आफ़्टरशॉक: Reasenberg और Jones (1989), देखे गए झटकों से a अपडेट।", "آفٹر شاکس: Reasenberg اور Jones (1989)، دیکھے گئے جھٹکوں سے a اپ ڈیٹ۔"),
          L("Trends: Gutenberg-Richter b-value by maximum likelihood (Aki-Utsu), completeness by maximum curvature.", "रुझान: अधिकतम संभावना से गुटेनबर्ग-रिक्टर b-मान (आकी-उत्सु)।", "رجحانات: زیادہ سے زیادہ امکان سے گوٹن برگ رکٹر b-قدر (آکی اتسو)۔"),
          L("Shaking at a place: Allen, Wald and Worden (2012) intensity prediction equation.", "जगह पर झटके: Allen, Wald और Worden (2012) तीव्रता समीकरण।", "جگہ پر جھٹکے: Allen، Wald اور Worden (2012) شدت کی مساوات۔"),
          L("Heat and cold: IMD criteria against each place's 10-year NASA POWER normal. Air: CPCB National AQI sub-indices for PM2.5 and PM10.", "गर्मी और ठंड: हर जगह के 10 साल के NASA POWER सामान्य से IMD मानदंड। हवा: PM2.5 और PM10 के CPCB राष्ट्रीय AQI।", "گرمی اور سردی: ہر جگہ کے 10 سال کے NASA POWER معمول سے IMD معیار۔ ہوا: PM2.5 اور PM10 کا CPCB قومی AQI۔")], numbered=False)
ui.note(L("Nobody can predict earthquakes. AapdaRadar shows what has happened, the long-term hazard and statistical aftershock chances, never a prediction.",
          "कोई भूकंप की भविष्यवाणी नहीं कर सकता। आपदा रडार दिखाता है कि क्या हुआ, लंबे समय का ख़तरा और आफ़्टरशॉक की सांख्यिकीय संभावना, कभी भविष्यवाणी नहीं।",
          "کوئی زلزلے کی پیشگوئی نہیں کر سکتا۔ آپدا ریڈار دکھاتا ہے کہ کیا ہوا، طویل مدتی خطرہ اور آفٹر شاک کا شماریاتی امکان، کبھی پیشگوئی نہیں۔"))
st.markdown(f"#### {L('Privacy', 'निजता', 'رازداری')}")
st.markdown(L("Everything works without an account. Signing in is optional; places and plans of guests stay in their own browser. AI questions and searches are never stored.",
              "सब कुछ बिना अकाउंट चलता है। साइन इन वैकल्पिक है; मेहमानों की जगहें और योजनाएँ उनके अपने ब्राउज़र में रहती हैं। एआई सवाल और खोज कभी सहेजी नहीं जातीं।",
              "سب کچھ بغیر اکاؤنٹ چلتا ہے۔ سائن ان اختیاری ہے؛ مہمانوں کی جگہیں اور منصوبے ان کے اپنے براؤزر میں رہتے ہیں۔ اے آئی سوال اور تلاش کبھی محفوظ نہیں ہوتیں۔"))
st.markdown(f"#### {L('SDGs', 'SDG', 'SDGs')}")
st.markdown(branding.sdg_badges(ui.lang()), unsafe_allow_html=True)
st.markdown(f"#### {L('Where AapdaRadar came from', 'आपदा रडार कहाँ से आया', 'آپدا ریڈار کہاں سے آیا')}")
st.markdown(L(f"It grows out of the author's Colab notebook [geo-ai-disaster-pipeline]({OLD_REPO}) (USGS quakes, K-means and Isolation Forest on a Folium map).",
              f"यह लेखक की Colab नोटबुक [geo-ai-disaster-pipeline]({OLD_REPO}) (USGS भूकंप, K-means और आइसोलेशन फ़ॉरेस्ट, Folium नक़्शे पर) से निकला है।",
              f"یہ مصنف کی Colab نوٹ بک [geo-ai-disaster-pipeline]({OLD_REPO}) (USGS زلزلے، K-means اور آئسولیشن فاریسٹ، Folium نقشے پر) سے نکلا ہے۔"))
st.markdown(f"#### {L('Official sources', 'आधिकारिक स्रोत', 'سرکاری ذرائع')}")
for x in content.links():
    st.markdown(f"- [{x['name']}]({x['url']}): {ui.tr(x['what'])}")
st.markdown(f"#### {L('Sister apps by Ibtidaa Tech', 'इब्तिदा टेक के दूसरे ऐप', 'ابتداء ٹیک کی دوسری ایپس')}")
st.markdown(" · ".join(f"[{n}]({u})" for n, u in SISTER_APPS.items()))
st.markdown(f"[{REPO_URL}]({REPO_URL}) · MCP: `python mcp_server.py`")
st.caption(f"{APP_FULL} v{APP_VERSION} · {COMPANY['name']} · " + L("Built by", "निर्माता", "تیار کنندہ") + f" [{AUTHOR['name']}]({AUTHOR['linkedin']})")
