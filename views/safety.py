import streamlit as st

from aapdaradar import ai, content, pdf, ui

t, L = ui.t, ui.L

ui.hero(t("nav_safety"),
        L("What to do before, during and after every common hazard in India, checked against NDMA guidance, with the numbers to call.",
          "भारत के हर आम ख़तरे से पहले, दौरान और बाद में क्या करें, NDMA की सलाह से जाँचा हुआ, कॉल करने के नंबरों के साथ।",
          "ہندوستان کے ہر عام خطرے سے پہلے، دوران اور بعد میں کیا کریں، NDMA کی رہنمائی سے جانچا ہوا، کال کرنے کے نمبروں کے ساتھ۔"))
ui.helplines(["112", "1078", "1070", "1077", "108", "101", "ndrf", "14416"])
guides = content.guides()
gid = st.segmented_control(L("Hazard", "ख़तरा", "خطرہ"), [g["id"] for g in guides], key="sf_g", required=True, default="earthquake",
                           format_func=lambda i: ui.tr(content.guide(i)["title"]))
g = content.guide(gid)
st.markdown(f"### :material/{g['icon']}: {ui.tr(g['title'])}")
ui.guide_block(g)
text = "\n".join([ui.tr(g["title"]), ""] + [f"{L('Before', 'पहले', 'پہلے')}: {ui.tr(x)}" for x in g["before"]]
                 + [f"{L('During', 'दौरान', 'دوران')}: {ui.tr(x)}" for x in g["during"]] + [f"{L('After', 'बाद में', 'بعد میں')}: {ui.tr(x)}" for x in g["after"]])
ui.read_aloud(text, key=f"sf_ra_{gid}")
st.download_button(t("download_pdf"), pdf.sitrep(ui.tr(g["title"]), "AapdaRadar", [
    {"heading": L("Before", "पहले", "پہلے"), "text": "\n".join("- " + ui.tr(x) for x in g["before"])},
    {"heading": L("During", "दौरान", "دوران"), "text": "\n".join("- " + ui.tr(x) for x in g["during"])},
    {"heading": L("After", "बाद में", "بعد میں"), "text": "\n".join("- " + ui.tr(x) for x in g["after"])},
    {"heading": t("sb_help"), "rows": [(h["number"], ui.tr(h["name"])) for h in content.helplines(["112", "1078", "1070", "1077", "108"])]}]),
    file_name=f"aapdaradar-{gid}-safety.pdf", mime="application/pdf", icon=":material/picture_as_pdf:")

st.markdown(f"#### {L('Ask a safety question', 'सुरक्षा का सवाल पूछें', 'حفاظت کا سوال پوچھیں')}")
c1, c2 = st.columns([4, 1])
with c2:
    spoken = ui.speech_box("sf_speech")
if spoken:
    st.session_state.sf_q = spoken
with c1:
    q = st.text_area(L("Question", "सवाल", "سوال"), key="sf_q", max_chars=600, height=80, label_visibility="collapsed",
                     placeholder=L("Is it safe to stay in a cracked house after an earthquake?", "भूकंप के बाद दरार वाले घर में रहना सुरक्षित है?",
                                   "زلزلے کے بعد دراڑ والے گھر میں رہنا محفوظ ہے؟"))
if st.button(L("Ask", "पूछें", "پوچھیں"), type="primary", icon=":material/forum:", key="sf_ask") and q.strip():
    with st.spinner(t("thinking")):
        st.session_state.sf_answer = ai.ask(q, ui.lang(), allow_cloud=ui.ai_gate())
if st.session_state.get("sf_answer"):
    ui.show_answer(st.session_state.sf_answer, "sf")

st.markdown(f"#### {L('Official sources', 'आधिकारिक स्रोत', 'سرکاری ذرائع')}")
for x in content.links(["sachet", "ndma", "imd", "ncs", "incois", "cwc"]):
    st.markdown(f"- [{x['name']}]({x['url']}): {ui.tr(x['what'])}")
