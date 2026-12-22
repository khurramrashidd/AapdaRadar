from datetime import UTC, datetime, timedelta

import streamlit as st

from aapdaradar import geo, services, ui

t, L = ui.t, ui.L

ui.hero(t("nav_report"),
        L("Felt an earthquake? Tell everyone how strong it was where you are. Reports are matched to a real quake and appear on the map; "
          "your place is rounded to about 1 km.",
          "भूकंप महसूस हुआ? सबको बताएँ कि आपकी जगह पर कितना तेज़ था। रिपोर्ट किसी असली भूकंप से मिलाई जाती है और नक़्शे पर दिखती है; "
          "आपकी जगह लगभग 1 किमी तक गोल की जाती है।",
          "زلزلہ محسوس ہوا؟ سب کو بتائیں کہ آپ کی جگہ پر کتنا تیز تھا۔ رپورٹ کسی اصلی زلزلے سے ملائی جاتی ہے اور نقشے پر دکھتی ہے؛ "
          "آپ کی جگہ تقریباً 1 کلومیٹر تک گول کی جاتی ہے۔"))
ui.note(L("If anyone is hurt or trapped, call 112 first.", "कोई घायल या फँसा हो तो पहले 112 पर कॉल करें।", "کوئی زخمی یا پھنسا ہو تو پہلے 112 پر کال کریں۔"))
db = ui.db()
f = ui.quakes()
FELT = {"not_felt": L("I did not feel it", "मुझे महसूस नहीं हुआ", "مجھے محسوس نہیں ہوا"), "weak": L("Weak: only a few people noticed", "हल्का: कुछ ही लोगों ने ध्यान दिया", "ہلکا: چند لوگوں نے ہی محسوس کیا"),
        "light": L("Light: windows and doors rattled", "मंद: खिड़कियाँ और दरवाज़े खड़के", "مدھم: کھڑکیاں اور دروازے کھڑکے"),
        "moderate": L("Moderate: everyone felt it, things moved", "मध्यम: सबको महसूस हुआ, चीज़ें हिलीं", "درمیانہ: سب کو محسوس ہوا، چیزیں ہلیں"),
        "strong": L("Strong: hard to stand, things fell", "तेज़: खड़ा होना मुश्किल, चीज़ें गिरीं", "تیز: کھڑا ہونا مشکل، چیزیں گریں"),
        "very_strong": L("Very strong: walls cracked", "बहुत तेज़: दीवारें चटकीं", "بہت تیز: دیواریں چٹخیں"),
        "severe": L("Severe: buildings damaged badly", "गंभीर: इमारतों को भारी नुक़सान", "شدید: عمارتوں کو بھاری نقصان")}
DAMAGE = {"none": L("No damage", "कोई नुक़सान नहीं", "کوئی نقصان نہیں"), "things_fell": L("Things fell off shelves", "अलमारी से चीज़ें गिरीं", "الماری سے چیزیں گریں"),
          "cracks": L("Cracks in plaster or walls", "प्लास्टर या दीवार में दरारें", "پلستر یا دیوار میں دراڑیں"),
          "heavy": L("Heavy damage", "भारी नुक़सान", "بھاری نقصان"), "collapse": L("Part or all of a building fell", "इमारत का हिस्सा या पूरी गिरी", "عمارت کا حصہ یا پوری گری")}
tabs = st.tabs([L("Reports so far", "अब तक की रिपोर्ट", "اب تک کی رپورٹیں"), L("Send my report", "मेरी रिपोर्ट भेजें", "میری رپورٹ بھیجیں")])
with tabs[0]:
    rows = services.reports(db, days=30)
    if not rows:
        st.info(L("No reports in the last 30 days.", "पिछले 30 दिनों में कोई रिपोर्ट नहीं।", "پچھلے 30 دنوں میں کوئی رپورٹ نہیں۔"))
    else:
        import folium

        m = ui.base_map((22.5, 82.0), 4)
        colors = {1: "#9AA5B1", 3: "#81C784", 4: "#FDD835", 5: "#FB8C00", 6: "#E53935", 7: "#B71C1C", 8: "#4A148C"}
        for r in rows:
            folium.CircleMarker([r["lat"], r["lon"]], radius=6, color="#fff", weight=1, fill=True, fill_color=colors.get(r["mmi"], "#9AA5B1"),
                                fill_opacity=0.9, tooltip=f"{FELT[r['felt']]} · {r.get('place') or ''} · M {r.get('quake_mag') or '-'}").add_to(m)
        ui.show_map(m, "rp_map", 420)
        for r in rows[:30]:
            c1, c2 = st.columns([6, 1])
            c1.markdown(f"**{ui.esc(FELT[r['felt']])}** · {ui.esc(r.get('place') or '')} {ui.esc(r.get('district') or '')} · {ui.ago(r['created'])}  \n"
                        + (L(f"Matched to M {r['quake_mag']} {r['quake_place']} (estimated here: {r['mmi_est']})", f"M {r['quake_mag']} {r['quake_place']} से मिलाया (यहाँ अनुमान: {r['mmi_est']})",
                             f"M {r['quake_mag']} {r['quake_place']} سے ملایا (یہاں اندازہ: {r['mmi_est']})") if r.get("quake_id") else "")
                        + (f"  \n{DAMAGE[r['damage']]}" if r["damage"] != "none" else "") + (f"  \n_{ui.esc(r['note'])}_" if r.get("note") else ""))
            if ui.signed_in() and r["uid"] != ui.uid() and c2.button(L("Flag", "रिपोर्ट करें", "رپورٹ کریں"), key=f"fl_{r['id']}", icon=":material/flag:"):
                try:
                    services.flag_report(db, ui.uid(), r["id"])
                    st.toast(L("Thanks. Flagged for a check.", "धन्यवाद। जाँच के लिए भेजा।", "شکریہ۔ جانچ کے لیے بھیجا۔"))
                except services.Problem as exc:
                    ui.problem(exc)
with tabs[1]:
    p = ui.need_profile(L("Sign in to send a felt report (so reports can be checked and misuse stopped).", "महसूस रिपोर्ट भेजने के लिए साइन इन करें (ताकि रिपोर्ट जाँची जा सकें और ग़लत इस्तेमाल रुके)।",
                          "محسوس رپورٹ بھیجنے کے لیے سائن ان کریں (تاکہ رپورٹیں جانچی جا سکیں اور غلط استعمال رکے)۔"))
    if p:
        place = ui.place_picker("rp", show_save=False)
        recent = [q for q in f.items if q["time"] >= (datetime.now(UTC) - timedelta(days=3)).isoformat()]
        if place:
            recent = sorted(recent, key=lambda q: geo.km(place["lat"], place["lon"], q["lat"], q["lon"]))[:15]
        opts = [""] + [q["id"] for q in recent]
        by_id = {q["id"]: q for q in recent}
        with st.form("felt"):
            qid = st.selectbox(L("Which earthquake (if you know)", "कौन सा भूकंप (अगर पता हो)", "کون سا زلزلہ (اگر پتا ہو)"), opts,
                               format_func=lambda i: L("Find it for me", "मेरे लिए ढूँढें", "میرے لیے ڈھونڈیں") if not i else f"{ui.quake_title(by_id[i])} · {ui.ago(by_id[i]['time'])}")
            felt = st.radio(L("What did you feel?", "आपने क्या महसूस किया?", "آپ نے کیا محسوس کیا؟"), list(FELT), format_func=FELT.get, index=3)
            damage = st.selectbox(L("Damage you saw", "आपने कौन सा नुक़सान देखा", "آپ نے کون سا نقصان دیکھا"), list(DAMAGE), format_func=DAMAGE.get)
            note = st.text_input(L("Anything else (no phone numbers)", "और कुछ (फ़ोन नंबर नहीं)", "اور کچھ (فون نمبر نہیں)"), max_chars=300)
            go = st.form_submit_button(t("send_review"), type="primary", icon=":material/send:")
        if go:
            if not place:
                st.error(t("err_place"))
            elif ui.use_post():
                try:
                    r = services.add_report(db, ui.uid(), {"lat": place["lat"], "lon": place["lon"], "place": place["name"], "felt": felt, "damage": damage,
                                                           "note": note, "quake_id": qid}, f.items)
                    if r["status"] == "live":
                        st.success(L(f"Thank you. Matched to M {r['quake_mag']} {r['quake_place']} and shown on the map.",
                                     f"धन्यवाद। M {r['quake_mag']} {r['quake_place']} से मिलाया और नक़्शे पर दिखाया।",
                                     f"شکریہ۔ M {r['quake_mag']} {r['quake_place']} سے ملایا اور نقشے پر دکھایا۔"))
                    else:
                        st.info(L("Thank you. No recent quake could be matched to your place, so it will appear after a check.",
                                  "धन्यवाद। आपकी जगह के लिए कोई हाल का भूकंप नहीं मिला, इसलिए जाँच के बाद दिखेगा।",
                                  "شکریہ۔ آپ کی جگہ کے لیے کوئی حالیہ زلزلہ نہیں ملا، اس لیے جانچ کے بعد دکھے گا۔"))
                except services.Problem as exc:
                    ui.problem(exc)
        st.caption(L("Also report to NCS's official 'Felt it' form so seismologists get it.", "NCS के आधिकारिक 'Felt it' फ़ॉर्म पर भी बताएँ ताकि भूकंप वैज्ञानिकों तक पहुँचे।",
                     "NCS کے سرکاری 'Felt it' فارم پر بھی بتائیں تاکہ ماہرین زلزلہ تک پہنچے۔"))
        st.link_button("NCS: Felt an earthquake?", "https://riseq.seismo.gov.in/riseq/earthquake", icon=":material/open_in_new:")
