import json

import streamlit as st

from aapdaradar import services, ui

t, L = ui.t, ui.L
db = ui.db()

ui.hero(t("nav_account"),
        L("Optional. Your profile, saved places, family plan and badges, and how to download or delete them.",
          "वैकल्पिक। आपकी प्रोफ़ाइल, सहेजी जगहें, परिवार योजना और बैज, और उन्हें डाउनलोड करने या मिटाने का तरीक़ा।",
          "اختیاری۔ آپ کی پروفائل، محفوظ جگہیں، خاندانی منصوبہ اور بیج، اور انہیں ڈاؤن لوڈ کرنے یا مٹانے کا طریقہ۔"))
p = ui.need_profile()
if p:
    ui.profile_form(p)
    st.markdown(f"#### {t('place_saved')}")
    for pl in services.places(db, ui.uid()):
        c1, c2 = st.columns([5, 1])
        c1.markdown(f"**{ui.esc(pl['name'])}** · {ui.esc(pl.get('district') or '')} {ui.esc(pl.get('state') or '')} · {pl['lat']:.3f}, {pl['lon']:.3f}")
        if c2.button(t("delete"), key=f"del_{pl['id']}"):
            services.delete_place(db, ui.uid(), pl["id"])
            st.rerun()
    st.divider()
    st.markdown(f"#### {L('What AapdaRadar keeps', 'आपदा रडार क्या रखता है', 'آپدا ریڈار کیا رکھتا ہے')}")
    ui.steps([L("Your display name, role and state. Not your email: you are stored under a scrambled code made from it.",
                "आपका दिखने वाला नाम, भूमिका और राज्य। आपका ईमेल नहीं: आप उससे बने एक बदले हुए कोड से रखे जाते हैं।",
                "آپ کا دکھنے والا نام، کردار اور ریاست۔ آپ کا ای میل نہیں: آپ اس سے بنے ایک بدلے ہوئے کوڈ سے رکھے جاتے ہیں۔"),
              L("Your saved places and family plan: private to you.", "आपकी सहेजी जगहें और परिवार योजना: सिर्फ़ आपकी।", "آپ کی محفوظ جگہیں اور خاندانی منصوبہ: صرف آپ کے۔"),
              L("Felt reports you send: shown to everyone with your place rounded to about 1 km.", "आपकी भेजी महसूस रिपोर्ट: सबको दिखती है, जगह लगभग 1 किमी तक गोल।",
                "آپ کی بھیجی محسوس رپورٹ: سب کو دکھتی ہے، جگہ تقریباً 1 کلومیٹر تک گول۔"),
              L("Never: your questions to the AI explainer or the places you search.", "कभी नहीं: एआई से पूछे सवाल या खोजी गई जगहें।", "کبھی نہیں: اے آئی سے پوچھے سوال یا تلاش کی گئی جگہیں۔")],
             numbered=False)
    uid = ui.uid()
    mine = {"profile": p, "places": services.places(db, uid), "plan": services.get_plan(db, uid), "reports": db.where("reports", uid=uid),
            "badges": services.badges(db, uid)}
    st.download_button(L("Download my data", "मेरा डेटा डाउनलोड करें", "میرا ڈیٹا ڈاؤن لوڈ کریں"), json.dumps(mine, ensure_ascii=False, indent=2, default=str),
                       file_name="aapdaradar-my-data.json", mime="application/json", icon=":material/download:")
    st.markdown(f"#### {L('Delete everything', 'सब कुछ मिटाएँ', 'سب کچھ مٹائیں')}")
    sure = st.checkbox(L("I understand this removes my profile, places, plan, reports and badges, and cannot be undone.",
                         "मैं समझता/समझती हूँ कि इससे मेरी प्रोफ़ाइल, जगहें, योजना, रिपोर्ट और बैज हट जाएँगे, और यह वापस नहीं होगा।",
                         "میں سمجھتا/سمجھتی ہوں کہ اس سے میری پروفائل، جگہیں، منصوبہ، رپورٹیں اور بیج ہٹ جائیں گے، اور یہ واپس نہیں ہوگا۔"))
    if st.button(L("Delete my data", "मेरा डेटा मिटाएँ", "میرا ڈیٹا مٹائیں"), type="primary", disabled=not sure, icon=":material/delete_forever:"):
        n = services.delete_my_data(db, uid)
        st.success(L(f"Deleted {n} records.", f"{n} रिकॉर्ड मिटाए गए।", f"{n} ریکارڈ مٹائے گئے۔"))
        ui.logout()
else:
    ui.note(L("Without an account, places and your plan are kept only in this browser (Near me and Family plan pages).",
              "बिना अकाउंट, जगहें और आपकी योजना सिर्फ़ इसी ब्राउज़र में रहती हैं (मेरे पास और परिवार योजना पेज)।",
              "بغیر اکاؤنٹ، جگہیں اور آپ کا منصوبہ صرف اسی براؤزر میں رہتے ہیں (میرے قریب اور خاندانی منصوبہ صفحات)۔"))
