import streamlit as st

from aapdaradar import components, content, pdf, services, ui

t, L = ui.t, ui.L

ui.hero(t("nav_prepare"),
        L("Make your family's emergency plan and tick off your emergency kit. Print it for the fridge. Without an account it stays in "
          "this browser; signed in, it follows you to every device.",
          "अपने परिवार की आपातकालीन योजना बनाएँ और आपातकालीन किट पर निशान लगाएँ। फ़्रिज पर लगाने के लिए छापें। बिना अकाउंट यह इसी ब्राउज़र में "
          "रहती है; साइन इन करने पर हर डिवाइस पर।",
          "اپنے خاندان کا ایمرجنسی منصوبہ بنائیں اور ایمرجنسی کٹ پر نشان لگائیں۔ فریج پر لگانے کے لیے چھاپیں۔ بغیر اکاؤنٹ یہ اسی براؤزر میں "
          "رہتا ہے؛ سائن ان کرنے پر ہر ڈیوائس پر۔"))
signed = ui.signed_in() and ui.me()
if signed:
    saved = services.get_plan(ui.db(), ui.uid())
    loaded = True
else:
    saved, loaded = components.device_data("plan", {})
FIELDS = [("meet_near", L("Meeting place near home", "घर के पास मिलने की जगह", "گھر کے پاس ملنے کی جگہ")),
          ("meet_far", L("Meeting place outside the neighbourhood", "मोहल्ले के बाहर मिलने की जगह", "محلے سے باہر ملنے کی جگہ")),
          ("contact_name", L("Out-of-town contact person", "शहर के बाहर का संपर्क व्यक्ति", "شہر سے باہر رابطے کا شخص")),
          ("contact_phone", L("Their phone number", "उनका फ़ोन नंबर", "ان کا فون نمبر")),
          ("school", L("School pickup plan", "स्कूल से लेने की योजना", "اسکول سے لینے کا منصوبہ")),
          ("work", L("Work or office plan", "काम या दफ़्तर की योजना", "کام یا دفتر کا منصوبہ")),
          ("medical", L("Medicines and medical needs", "दवाइयाँ और चिकित्सा ज़रूरतें", "دوائیں اور طبی ضرورتیں")),
          ("pets", L("Pets and animals", "पालतू और पशु", "پالتو اور مویشی")),
          ("utilities", L("Where to switch off gas, water and electricity", "गैस, पानी और बिजली कहाँ बंद करें", "گیس، پانی اور بجلی کہاں بند کریں")),
          ("notes", L("Other notes", "अन्य बातें", "دیگر باتیں"))]
kit = content.kit()
ver = "1" if loaded else "0"
with st.form("plan_form"):
    st.markdown(f"#### {L('Family plan', 'परिवार योजना', 'خاندانی منصوبہ')}")
    c1, c2 = st.columns(2)
    vals = {}
    for i, (k, label) in enumerate(FIELDS):
        vals[k] = (c1 if i % 2 == 0 else c2).text_input(label, value=saved.get(k, ""), max_chars=300, key=f"pl_{k}_{ver}")
    st.markdown(f"#### {L('Emergency kit', 'आपातकालीन किट', 'ایمرجنسی کٹ')}")
    have = set(saved.get("kit", []))
    ticks = []
    cols = st.columns(2)
    for i, item in enumerate(kit):
        if cols[i % 2].checkbox(ui.tr(item), value=i in have, key=f"pl_kit_{i}_{ver}"):
            ticks.append(i)
    go = st.form_submit_button(t("save"), type="primary", icon=":material/check:")
if go:
    if signed:
        try:
            services.save_plan(ui.db(), ui.uid(), vals, ticks)
            st.success(t("saved"))
        except services.Problem as exc:
            ui.problem(exc)
    else:
        components.device_save("plan", {**vals, "kit": ticks})
        st.rerun()
st.progress(len(have) / len(kit), text=L(f"Kit ready: {len(have)} of {len(kit)}", f"किट तैयार: {len(kit)} में से {len(have)}", f"کٹ تیار: {len(kit)} میں سے {len(have)}"))
rows = [(label, saved.get(k, "")) for k, label in FIELDS]
b = pdf.plan(L("Our family emergency plan", "हमारी पारिवारिक आपातकालीन योजना", "ہمارا خاندانی ایمرجنسی منصوبہ"), rows,
             L("Emergency kit", "आपातकालीन किट", "ایمرجنسی کٹ"), [(ui.tr(x), i in have) for i, x in enumerate(kit)],
             [(h["number"], ui.tr(h["name"])) for h in content.helplines(["112", "1078", "1070", "1077", "108", "101"])], t("sb_help"))
st.download_button(t("download_pdf"), b, file_name="aapdaradar-family-plan.pdf", mime="application/pdf", icon=":material/picture_as_pdf:")
if not signed:
    st.caption(L("Saved only in this browser. Sign in (optional) to keep it on every device.", "सिर्फ़ इसी ब्राउज़र में सहेजा। हर डिवाइस पर रखने के लिए साइन इन करें (वैकल्पिक)।",
                 "صرف اسی براؤزر میں محفوظ۔ ہر ڈیوائس پر رکھنے کے لیے سائن ان کریں (اختیاری)۔"))
st.markdown(f"#### {L('Drills to practise', 'अभ्यास के लिए ड्रिल', 'مشق کے لیے ڈرل')}")
for d in content.drills():
    with st.expander(ui.tr(d["title"])):
        ui.steps(d["steps"])
