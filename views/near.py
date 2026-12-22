import streamlit as st

from aapdaradar import placeview, ui

t, L = ui.t, ui.L

ui.hero(t("nav_near"),
        L("Type your village, town or city (or latitude, longitude). See quakes that may have been felt there, your seismic zone, "
          "alerts nearby, and next week's heat, cold, rain, wind, air and river outlook.",
          "अपना गाँव, क़स्बा या शहर (या अक्षांश, देशांतर) लिखें। वहाँ महसूस हुए हो सकने वाले भूकंप, आपका भूकंपीय ज़ोन, पास की चेतावनियाँ, और अगले "
          "हफ़्ते की गर्मी, ठंड, बारिश, हवा, प्रदूषण और नदी का हाल देखें।",
          "اپنا گاؤں، قصبہ یا شہر (یا عرض بلد، طول بلد) لکھیں۔ وہاں محسوس ہو سکنے والے زلزلے، آپ کا زلزلہ زون، قریب کے انتباہات، اور اگلے "
          "ہفتے کی گرمی، سردی، بارش، ہوا، آلودگی اور دریا کا حال دیکھیں۔"))
place = ui.place_picker("near")
if place:
    r = st.select_slider(L("Earthquake search radius", "भूकंप खोज दायरा", "زلزلہ تلاش کا دائرہ"), [100, 200, 300, 500, 1000], value=300, key="near_r",
                         format_func=lambda x: f"{x} {t('km')}")
    placeview.render(place, "nearpv", radius_km=float(r))
else:
    ui.note(L("Start by typing a place above. Saved places appear here for one tap next time.", "ऊपर जगह लिखकर शुरू करें। सहेजी जगहें अगली बार एक टैप में मिलेंगी।",
              "اوپر جگہ لکھ کر شروع کریں۔ محفوظ جگہیں اگلی بار ایک ٹیپ میں ملیں گی۔"))
