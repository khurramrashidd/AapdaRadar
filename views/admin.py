import streamlit as st

from aapdaradar import config, services, snapshot, sources, store, ui

t, L = ui.t, ui.L
db = ui.db()

if not ui.is_admin():
    st.error(t("err_not_allowed"))
    st.stop()

st.markdown(f"## {t('nav_admin')}")
kind = "Firestore (apps/" + config.FIRESTORE_APP + ")" if isinstance(db, store.FirestoreStore) else t("memory_store")
st.caption(f"{t('storage')}: {kind}" + (f" · {store.db_error()}" if store.db_error() else ""))
q = services.queues(db)
i = services.impact(db)
ui.stats([(k, len(v)) for k, v in q.items()] + [(L("Members", "सदस्य", "اراکین"), i["members"]), (L("Plans", "योजनाएँ", "منصوبے"), i["plans"])])
tabs = st.tabs([L("Data sources", "डेटा स्रोत", "ڈیٹا ذرائع"), L("Pending reports", "बाक़ी रिपोर्ट", "زیر التوا رپورٹیں"), L("Flagged reports", "शिकायत वाली रिपोर्ट", "شکایت والی رپورٹیں"),
                L("Feedback", "राय", "رائے"), L("Members", "सदस्य", "اراکین")])
with tabs[0]:
    h = sources.health()
    if h:
        st.dataframe([{L("Source", "स्रोत", "ذریعہ"): sources.SOURCE_NAMES.get(k, k), "ok": v["ok"], "fail": v["fail"], L("Last", "पिछला", "پچھلا"): "ok" if v["last_ok"] else "fail",
                       L("Error", "त्रुटि", "خرابی"): v["last_error"], L("When", "कब", "کب"): v["when"]} for k, v in sorted(h.items())], hide_index=True, width="stretch")
    else:
        st.caption(L("No source called yet on this server.", "इस सर्वर पर अभी कोई स्रोत नहीं बुलाया गया।", "اس سرور پر ابھی کوئی ذریعہ نہیں بلایا گیا۔"))
    snap = snapshot.load()
    st.caption(f"Snapshot: {snap.get('kind')} · {snapshot.made_text(snap) or '-'} · {len(snap.get('quakes', []))} quakes · {len(snapshot.daily_rows())} daily rows")
    if st.button(L("Clear the data cache", "डेटा कैश साफ़ करें", "ڈیٹا کیش صاف کریں"), icon=":material/refresh:"):
        sources.clear_cache()
        st.rerun()


def report_box(r: dict, key: str, actions) -> None:
    with st.container(border=True):
        st.markdown(f"**{r['felt']}** · {ui.esc(r.get('place') or '')} · {r.get('district') or ''} {r.get('state') or ''} · {r['name']} · {ui.ago(r['created'])} · "
                    f"flags {r.get('flags', 0)}" + (" · **hidden**" if r.get("hidden") else ""))
        if r.get("note"):
            st.write(r["note"])
        cols = st.columns(len(actions) + 1)
        for c, a in zip(cols, actions, strict=False):
            if c.button(a, key=f"{a}_{key}"):
                services.moderate(db, r["id"], a)
                st.rerun()
        if cols[-1].button(L("Block the writer", "लेखक को ब्लॉक करें", "لکھنے والے کو بلاک کریں"), key=f"blk_{key}"):
            services.block_user(db, r["uid"])
            st.rerun()


with tabs[1]:
    for r in q["pending"]:
        report_box(r, f"p_{r['id']}", ("approve", "reject"))
    if not q["pending"]:
        st.caption(t("no_events"))
with tabs[2]:
    for r in q["flagged"]:
        report_box(r, f"f_{r['id']}", ("hide", "unhide", "reject"))
    if not q["flagged"]:
        st.caption(t("no_events"))
with tabs[3]:
    for fb in q["feedback"]:
        with st.container(border=True):
            st.markdown(f"{'★' * int(fb.get('rating') or 0)} · {fb.get('lang', '')} · {fb.get('created', '')[:10]}")
            st.write(fb["text"])
            if st.button(L("Done", "हो गया", "ہو گیا"), key=f"fb_{fb['id']}"):
                services.close_feedback(db, fb["id"])
                st.rerun()
with tabs[4]:
    users = db.all("users")
    for u in users[:300]:
        c1, c2 = st.columns([4, 1])
        c1.markdown(f"{ui.esc(u['name'])} · {u.get('role', '')} · {u.get('state', '')} · `{u['id'][:8]}`" + (" · **blocked**" if u.get("blocked") else ""))
        if c2.button(L("Unblock", "अनब्लॉक", "ان بلاک") if u.get("blocked") else L("Block", "ब्लॉक", "بلاک"), key=f"ub_{u['id']}"):
            services.block_user(db, u["id"], not u.get("blocked"))
            st.rerun()
