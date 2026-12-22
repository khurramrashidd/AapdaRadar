import streamlit as st

from aapdaradar import content, services, ui

t, L = ui.t, ui.L

ui.hero(t("nav_kids"),
        L("How earthquakes, cyclones, floods and heat work, school drills to practise, and a quiz with badges for students and teachers.",
          "भूकंप, चक्रवात, बाढ़ और गर्मी कैसे होते हैं, स्कूल में अभ्यास, और छात्रों-शिक्षकों के लिए बैज वाली क्विज़।",
          "زلزلے، طوفان، سیلاب اور گرمی کیسے ہوتے ہیں، اسکول میں مشقیں، اور طلبہ و اساتذہ کے لیے بیج والا کوئز۔"))
tabs = st.tabs([L("How it works", "यह कैसे होता है", "یہ کیسے ہوتا ہے"), L("Drills", "अभ्यास", "مشقیں"), L("Quiz and badges", "क्विज़ और बैज", "کوئز اور بیج")])
with tabs[0]:
    for i, x in enumerate(content.kids_explain()):
        st.markdown(f"#### :material/{x['icon']}: {ui.tr(x['title'])}")
        st.markdown(f'<div class="hs-letter" dir="auto">{ui.esc(ui.tr(x["text"]))}</div>', unsafe_allow_html=True)
        ui.read_aloud(ui.tr(x["text"]), key=f"kd_ra_{i}")
with tabs[1]:
    for d in content.drills():
        st.markdown(f"#### {ui.tr(d['title'])}")
        ui.steps(d["steps"])
with tabs[2]:
    topics = content.quiz_topics()
    mine = services.badges(ui.db(), ui.uid()) if ui.signed_in() and ui.me() else []
    if mine:
        st.markdown(" ".join(f'<span class="hs-badge">{ui.esc(ui.tr(topics[x]))}</span>' for x in mine if x in topics), unsafe_allow_html=True)
    st.session_state.setdefault("kd_topic", "earthquake")
    topic = st.segmented_control(L("Topic", "विषय", "موضوع"), list(topics), format_func=lambda k: ui.tr(topics[k]), key="kd_topic", required=True)
    qs = content.quiz(topic)
    with st.form(f"quiz_{topic}"):
        picks = {}
        for i, q in enumerate(qs):
            picks[i] = st.radio(f"{i + 1}. {ui.tr(q['q'])}", range(len(q["options"])), index=None, format_func=lambda j, q=q: ui.tr(q["options"][j]),
                                key=f"kd_{topic}_{i}")
        go = st.form_submit_button(L("Check my answers", "मेरे जवाब जाँचें", "میرے جواب جانچیں"), type="primary")
    if go:
        right, total = services.quiz_score(qs, picks)
        st.markdown(f"### {right} / {total}")
        for i, q in enumerate(qs):
            (st.success if picks.get(i) == q["answer"] else st.error)(f"{i + 1}. {ui.tr(q['options'][q['answer']])}: {ui.tr(q['why'])}")
        if ui.signed_in() and ui.me():
            if services.award_badge(ui.db(), ui.uid(), topic, right, total):
                st.balloons()
                st.success(L("New badge earned!", "नया बैज मिला!", "نیا بیج ملا!"))
        elif right / total >= 0.8:
            st.info(L("Great score! Sign in to keep your badges.", "बढ़िया स्कोर! बैज रखने के लिए साइन इन करें।", "زبردست اسکور! بیج رکھنے کے لیے سائن ان کریں۔"))
