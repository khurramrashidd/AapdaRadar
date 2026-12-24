"""Streamlit glue: language, text size, optional sign-in, limits, storage, the live data with its source labels,
maps, quake and alert cards, the place picker, sidebar, header and footer."""

from __future__ import annotations

import html
import os
import re
import time
import uuid
from datetime import UTC, datetime

import streamlit as st

from . import APP_NAME, branding, components, config, content, geo, i18n, llm, seismo, services, snapshot, sources, store
from .guard import UsageGuard

PAGES = {k: f"views/{k}.py" for k in (
    "home", "digest", "quakes", "alerts", "india", "near", "weather", "tsunami", "aftershocks", "trends", "history", "safety",
    "prepare", "relief", "report", "past", "kids", "sitrep", "lite", "impact", "account", "feedback", "about", "admin")}
LANG_SPEECH = {"en": "en-IN", "hi": "hi-IN", "ur": "ur-IN"}


# ------------------------------------------------------------------ language and text size
def lang() -> str:
    value = st.session_state.get("lang", "en")
    return value if value in i18n.LANGUAGES else "en"


def t(key: str, **kwargs) -> str:
    return i18n.translate(key, lang(), **kwargs)


def L(en: str, hi: str, ur: str) -> str:
    """Page text written in all three languages at the place it is used."""
    return {"en": en, "hi": hi, "ur": ur}[lang()]


def tr(value) -> str:
    return content.tr(value, lang())


def rtl() -> bool:
    return lang() == "ur"


def esc(text) -> str:
    return html.escape(str(text if text is not None else ""))


PERSIST = ("lang", "text_size")


def keep_widget_state() -> None:
    """Keep the sidebar choices when the visitor moves between pages."""
    st.session_state._login_n = 0
    st.session_state._run_n = st.session_state.get("_run_n", 0) + 1
    st.session_state.setdefault("lang", "en")
    st.session_state.setdefault("text_size", "normal")
    for key in PERSIST:
        if key in st.session_state:
            st.session_state[key] = st.session_state[key]


# ------------------------------------------------------------------ shared objects
@st.cache_resource(show_spinner=False)
def guard() -> UsageGuard:
    return UsageGuard()


@st.cache_resource(show_spinner=False)
def _store():
    return store.open_store()


def db():
    return _store()


def visitor_id() -> str:
    if "visitor" not in st.session_state:
        st.session_state.visitor = uuid.uuid4().hex
    return st.session_state.visitor


# ------------------------------------------------------------------ sign-in (optional)
def dev_login() -> bool:
    """AAPDARADAR_DEV_LOGIN=1 lets you sign in with any email on your own computer, to test without Google.
    Never set it on Streamlit Cloud."""
    return os.environ.get("AAPDARADAR_DEV_LOGIN", "") == "1"


def signed_in() -> bool:
    if dev_login():
        return bool(st.session_state.get("dev_email"))
    if not config.auth_configured():
        return False
    try:
        return bool(st.user.is_logged_in)
    except Exception:  # noqa: BLE001
        return False


def email() -> str:
    if not signed_in():
        return ""
    if dev_login():
        return st.session_state.get("dev_email", "").strip().lower()
    return str(getattr(st.user, "email", "") or "").strip().lower()


def google_name() -> str:
    if dev_login():
        return st.session_state.get("dev_email", "").split("@")[0].title()
    return str(getattr(st.user, "name", "") or "") if signed_in() else ""


def uid() -> str:
    return services.uid_of(email()) if signed_in() else ""


def me() -> dict | None:
    """The signed-in member's profile, read at most once a minute per visitor (saves Firestore reads)."""
    if not signed_in():
        return None
    who, now = uid(), time.monotonic()
    hit = st.session_state.get("_me")
    if hit and hit[0] == who and now - hit[1] < 60:
        return hit[2]
    p = services.profile(db(), who)
    st.session_state._me = (who, now, p)
    return p


def forget_me() -> None:
    st.session_state.pop("_me", None)


def is_admin() -> bool:
    return signed_in() and email() in config.admin_emails()


def login_button(key: str = "login") -> None:
    if dev_login():
        with st.form(f"dev_{key}", border=False):
            value = st.text_input(t("dev_email"), placeholder="you@example.com")
            if st.form_submit_button(t("sign_in"), icon=":material/login:") and "@" in value:
                st.session_state.dev_email = value.strip().lower()
                st.rerun()
        return
    if not config.auth_configured():
        st.caption(t("signin_off"))
        return
    if st.button(t("sign_in_google"), key=key, icon=":material/login:", type="primary", width="stretch"):
        # A flat [auth] table (as written by scripts/firebase_setup.py) is the default provider; [auth.google] is named.
        if "google" in st.secrets.get("auth", {}):
            st.login("google")
        else:
            st.login()


def logout() -> None:
    forget_me()
    if dev_login():
        st.session_state.pop("dev_email", None)
        st.rerun()
    st.logout()


def need_profile(reason: str = "") -> dict | None:
    """Sign-in or the short profile form when a feature needs an account. Returns the profile or None."""
    if not signed_in():
        st.markdown(f'<div class="hs-note">{esc(reason or t("need_signin"))}</div>', unsafe_allow_html=True)
        st.session_state._login_n = st.session_state.get("_login_n", 0) + 1
        login_button(key=f"login_{st.session_state._login_n}")
        return None
    p = me()
    if p is None:
        if st.session_state.get("_profile_shown") == st.session_state.get("_run_n", 0):
            st.markdown(f'<div class="hs-note">{esc(t("profile_title"))}</div>', unsafe_allow_html=True)
        else:
            st.session_state._profile_shown = st.session_state.get("_run_n", 0)
            profile_form()
        return None
    if p.get("blocked"):
        st.error(t("err_blocked"))
        return None
    return p


def profile_form(existing: dict | None = None) -> None:
    st.markdown(f"#### {t('profile_title')}")
    st.caption(t("profile_why"))
    e = existing or {}
    with st.form("profile_form"):
        name = st.text_input(t("f_name"), value=e.get("name") or google_name(), max_chars=40)
        roles = list(services.ROLES)
        role = st.selectbox(t("f_role"), roles, index=roles.index(e["role"]) if e.get("role") in roles else 0,
                            format_func=lambda r: t(f"role_{r}"))
        c1, c2 = st.columns(2)
        states = [""] + geo.states()
        state = c1.selectbox(t("f_state"), states, index=states.index(e.get("state", "")) if e.get("state", "") in states else 0,
                             format_func=lambda s: s or "-")
        district = c2.text_input(t("f_district"), value=e.get("district", ""), max_chars=60)
        st.caption(t("profile_private"))
        if st.form_submit_button(t("save"), type="primary", icon=":material/check:"):
            try:
                services.save_profile(db(), uid(), {"name": name, "role": role, "state": state, "district": district})
                forget_me()
                st.success(t("saved"))
                st.rerun()
            except services.Problem as exc:
                problem(exc)


def problem(exc: services.Problem) -> None:
    st.error(t(str(exc)))


# ------------------------------------------------------------------ limits
def use_ai() -> bool:
    action = "ai_signed" if signed_in() else "ai"
    who = uid() or visitor_id()
    if guard().try_use(who, action):
        return True
    st.warning(t("limit_ai", minutes=guard().minutes_until_free(who, action)))
    return False


def use_post() -> bool:
    who = uid() or visitor_id()
    if guard().try_use(who, "posts"):
        return True
    st.warning(t("limit_posts", minutes=guard().minutes_until_free(who, "posts")))
    return False


def use_data() -> bool:
    who = uid() or visitor_id()
    if guard().try_use(who, "data"):
        return True
    st.warning(t("limit_data", minutes=guard().minutes_until_free(who, "data")))
    return False


def allow_cloud() -> bool:
    return guard().allow_daily("cloud_text")


def ai_gate():
    """Pass as allow_cloud= to the AI helpers: the daily cloud check, or False when this visitor's hourly limit is used."""
    return allow_cloud if use_ai() else False


# ------------------------------------------------------------------ live data
def quakes() -> sources.Fetch:
    return sources.recent_quakes(30)


def events() -> sources.Fetch:
    return sources.all_events(30)


def sachet() -> sources.Fetch:
    return sources.sachet()


def ago(iso: str) -> str:
    dt = sources.parse_time(iso)
    if not dt:
        return ""
    mins = max(0, int((datetime.now(UTC) - dt).total_seconds() // 60))
    if mins < 60:
        return t("ago_min", n=mins)
    if mins < 48 * 60:
        return t("ago_h", n=mins // 60)
    return t("ago_d", n=mins // 1440)


def local_time(iso: str) -> str:
    """UTC time shown in IST, the time everyone in India uses."""
    dt = sources.parse_time(iso)
    if not dt:
        return ""
    return (dt + sources.IST).strftime("%d %b %Y, %H:%M IST")


def data_banner(f: sources.Fetch) -> None:
    """Which sources answered, and a clear warning when the data is a snapshot or sample."""
    kind = f.get("source", "")
    if kind == "sample":
        st.error(t("data_sample"))
    elif kind == "snapshot":
        st.warning(t("data_snapshot", when=snapshot.made_text() or "-"))
    elif f.get("error"):
        st.caption(t("data_partial") + " " + f["error"][:220])
    names = [sources.SOURCE_NAMES.get(s, s) for s in kind.split("+") if s]
    when = sources.parse_time(f.get("fetched"))
    stamp = (when + sources.IST).strftime("%H:%M IST") if when else ""
    st.markdown(f'<div class="ar-src">{esc(t("data_from"))}: <b>{esc(" · ".join(names))}</b>'
                f'{" · " + esc(t("updated", when=stamp)) if stamp else ""}</div>', unsafe_allow_html=True)


@st.cache_data(ttl=600, show_spinner=False, max_entries=24)
def zones_for(rows: list[dict], eps_km: float, min_samples: int) -> tuple[list[int], list[dict]]:
    labels, zones = seismo.hot_zones(rows, eps_km, min_samples)
    return labels, [z.__dict__ for z in zones]


@st.cache_data(ttl=600, show_spinner=False, max_entries=24)
def unusual_for(rows: list[dict], share: float, lang_: str) -> list[dict]:
    return seismo.unusual(rows, share, lang_)


def in_india_region(q: dict) -> bool:
    return geo.in_bbox(q["lat"], q["lon"], geo.INDIA_BBOX)


# ------------------------------------------------------------------ cards and widgets
def hero(title: str, text: str) -> None:
    st.markdown(f'<div class="hs-hero"><h1>{esc(title)}</h1><p>{esc(text)}</p></div>', unsafe_allow_html=True)


def note(text: str) -> None:
    st.markdown(f'<div class="hs-note">{esc(text)}</div>', unsafe_allow_html=True)


def steps(lines: list, numbered: bool = True) -> None:
    out = []
    for i, line in enumerate(lines, 1):
        text = tr(line) if isinstance(line, dict) else str(line)
        lead = f"<b>{i}.</b> " if numbered else "<b>&bull;</b> "
        out.append(f'<div class="hs-step">{lead}{esc(text)}</div>')
    st.markdown("".join(out), unsafe_allow_html=True)


def tel(number: str) -> str:
    return "".join(ch for ch in number if ch.isdigit() or ch == "+")


def helpline_html(ids: list[str]) -> str:
    rows = [content.helpline(h) for h in ids]
    links = [f'<a href="tel:{tel(h["number"])}"><b>{esc(h["number"])}</b>{esc(tr(h["name"]))}</a>' for h in rows if h]
    return f'<div class="hs-help">{"".join(links)}</div>'


def helplines(ids: list[str]) -> None:
    st.markdown(helpline_html(ids), unsafe_allow_html=True)


def pill(text: str, kind: str = "") -> str:
    return f'<span class="hs-pill {kind}">{esc(text)}</span>'


def stats(items: list[tuple[str, object]]) -> None:
    cells = "".join(f"<div><span>{esc(k)}</span><b>{esc(v)}</b></div>" for k, v in items)
    st.markdown(f'<div class="hs-stats">{cells}</div>', unsafe_allow_html=True)


def read_aloud(text: str, key: str) -> None:
    components.read_aloud(text, LANG_SPEECH[lang()], t("read_aloud"), t("stop"), key=key, novoice=t("no_voice"))


def speech_box(key: str) -> str | None:
    return components.live_speech(LANG_SPEECH[lang()], {"start": t("speak"), "stop": t("stop"), "listening": t("listening"),
                                                        "unsupported": t("speech_off"), "error": ""}, key=key)


def show_answer(ans, key: str) -> None:
    if ans.crisis:
        st.error(ans.text)
        helplines(["14416", "112"])
        return
    if ans.emergency:
        st.error(ans.text)
        helplines(["112", "108"])
        return
    st.markdown(f'<div class="hs-letter" dir="auto">{esc(ans.text)}</div>', unsafe_allow_html=True)
    who = llm.PROVIDER_LABELS.get(ans.provider, ans.provider) if ans.provider != "rules" else t("builtin")
    st.caption(t("written_by", who=who) + " " + t("ai_check"))
    read_aloud(ans.text, key=f"ra_{key}")


def level_name(level: str | None) -> str:
    return t(f"level_{level}") if level in ("red", "orange", "yellow", "green") else ""


def quake_title(q: dict) -> str:
    return f"M {q['mag']:.1f} · {q['place'] or '-'}"


def quake_rows(rows: list[dict], limit: int = 20, extra=None) -> None:
    """Quake cards: magnitude badge, place, time, depth and sources. `extra(q)` adds a right-hand note."""
    out = []
    for q in rows[:limit]:
        right = extra(q) if extra else ago(q["time"])
        srcs = " · ".join(sources.SOURCE_NAMES.get(s, s) for s in q.get("sources") or [q["source"]])
        flag = f' {pill(L("tsunami check", "सुनामी जाँच", "سونامی جانچ"), "announced")}' if seismo.tsunami_risk(q) != "none" else ""
        out.append(f'<div class="ar-q" style="--c:{branding.mag_color(q["mag"])}"><div class="m">{q["mag"]:.1f}</div>'
                   f'<div><div class="p">{esc(q["place"] or "-")}{flag}</div><div class="s">{esc(local_time(q["time"]))} · '
                   f'{esc(t("depth"))} {q["depth"]:.0f} {esc(t("km"))} · {esc(srcs)}</div></div><div class="r">{esc(right)}</div></div>')
    st.markdown("".join(out) or f'<div class="hs-note">{esc(t("no_events"))}</div>', unsafe_allow_html=True)


def event_cards(rows: list[dict], limit: int = 20) -> None:
    out = []
    for e in rows[:limit]:
        col = branding.LEVEL.get(e.get("level"), branding.LEVEL[None])
        lv = f'<span class="lv">{esc(level_name(e.get("level")))}</span>' if e.get("level") else ""
        src = sources.SOURCE_NAMES.get(e["source"], e["source"])
        bits = [content.kind_name(e["kind"], lang()), e.get("country") or "", e.get("severity") or "", src,
                ago(e["start"]) if e.get("start") else ""]
        link = f' · <a href="{esc(e["url"])}" target="_blank">{esc(t("official"))}</a>' if e.get("url") else ""
        out.append(f'<div class="ar-alert" style="--c:{col}"><h4>{lv}{esc(e["title"])}</h4>'
                   f'<p>{esc(" · ".join(b for b in bits if b))}{link}</p></div>')
    st.markdown("".join(out) or f'<div class="hs-note">{esc(t("no_events"))}</div>', unsafe_allow_html=True)


def guide_block(g: dict, phases=("before", "during", "after")) -> None:
    titles = {"before": L("Before", "पहले", "پہلے"), "during": L("During", "दौरान", "دوران"), "after": L("After", "बाद में", "بعد میں")}
    cols = st.columns(len(phases))
    for c, ph in zip(cols, phases, strict=True):
        with c:
            st.markdown(f"**{titles[ph]}**")
            steps(g[ph], numbered=False)


# ------------------------------------------------------------------ maps
def base_map(center=(22.5, 80.0), zoom: int = 4, india_outline: bool = True):
    import folium

    m = folium.Map(location=list(center), zoom_start=zoom, tiles="OpenStreetMap", control_scale=True, prefer_canvas=True)
    if india_outline:
        folium.GeoJson(geo.india_geojson(), name="India", style_function=lambda _: {"color": "#0F4784", "weight": 1.2, "fillOpacity": 0},
                       interactive=False).add_to(m)
    return m


def add_quakes(m, rows: list[dict], labels: list[int] | None = None, highlight: set[str] | None = None) -> None:
    import folium

    zone_colors = ["#7B1FA2", "#00838F", "#AD1457", "#283593", "#2E7D32", "#EF6C00", "#5D4037", "#1565C0", "#C62828", "#558B2F"]
    for i, q in enumerate(rows):
        color = branding.depth_color(q["depth"]) if labels is None else (zone_colors[labels[i] % len(zone_colors)] if labels[i] >= 0 else "#9AA5B1")
        hl = highlight and q["id"] in highlight
        tip = f"M {q['mag']:.1f} · {q['place']} · {local_time(q['time'])} · {q['depth']:.0f} km"
        folium.CircleMarker([q["lat"], q["lon"]], radius=max(3.0, (q["mag"] - 1.5) * 2.4), color="#C62828" if hl else "#ffffff",
                            weight=3 if hl else 0.6, fill=True, fill_color=color, fill_opacity=0.8, tooltip=tip).add_to(m)


def add_events(m, rows: list[dict]) -> None:
    import folium

    icons = {"cyclone": "cloud", "flood": "tint", "wildfire": "fire", "volcano": "exclamation-sign", "drought": "certificate",
             "earthquake": "flash", "storm": "cloud", "landslide": "warning-sign"}
    colors = {"red": "red", "orange": "orange", "green": "green", "yellow": "beige"}
    for e in rows:
        if e.get("lat") is None:
            continue
        folium.Marker([e["lat"], e["lon"]], tooltip=f"{content.kind_name(e['kind'], lang())}: {e['title']}",
                      icon=folium.Icon(color=colors.get(e.get("level") or "", "blue"), icon=icons.get(e["kind"], "info-sign"))).add_to(m)


def add_place(m, place: dict, radius_km: float | None = None) -> None:
    import folium

    folium.Marker([place["lat"], place["lon"]], tooltip=place["name"], icon=folium.Icon(color="darkblue", icon="home")).add_to(m)
    if radius_km:
        folium.Circle([place["lat"], place["lon"]], radius=radius_km * 1000, color="#0F4784", weight=1, fill=False, dash_array="6").add_to(m)


def show_map(m, key: str, height: int = 460) -> None:
    from streamlit_folium import st_folium

    st_folium(m, key=key, height=height, use_container_width=True, returned_objects=[])


def depth_legend() -> None:
    st.markdown(" ".join(f'<span class="hs-pill" style="border-left:8px solid {c}">{esc(x)}</span>' for x, c in (
        (L("Shallow < 70 km", "उथला < 70 किमी", "اتھلا < 70 کلومیٹر"), branding.depth_color(10)),
        (L("Intermediate 70-300 km", "मध्यम 70-300 किमी", "درمیانہ 70-300 کلومیٹر"), branding.depth_color(100)),
        (L("Deep > 300 km", "गहरा > 300 किमी", "گہرا > 300 کلومیٹر"), branding.depth_color(400)))), unsafe_allow_html=True)


# ------------------------------------------------------------------ place picker
LATLON = re.compile(r"^\s*(-?\d{1,2}(?:\.\d+)?)\s*[, ]\s*(-?\d{1,3}(?:\.\d+)?)\s*$")


def saved_places() -> list[dict]:
    if signed_in() and me():
        return services.places(db(), uid())
    run = st.session_state.get("_run_n", 0)
    hit = st.session_state.get("_places_run")
    if hit and hit[0] == run:
        return hit[1]
    rows, _ = components.device_data("places", [])
    rows = [r for r in rows if isinstance(r, dict) and "lat" in r]
    st.session_state._places_run = (run, rows)
    return rows


def save_place(place: dict) -> None:
    if signed_in() and me():
        try:
            services.add_place(db(), uid(), {"name": place["name"], "lat": place["lat"], "lon": place["lon"], "kind": "home"})
            st.toast(t("saved"))
        except services.Problem as exc:
            problem(exc)
        return
    rows = saved_places()
    if not any(abs(r["lat"] - place["lat"]) < 1e-4 and abs(r["lon"] - place["lon"]) < 1e-4 for r in rows):
        rows = (rows + [{"name": place["name"], "lat": place["lat"], "lon": place["lon"]}])[-services.MAX_PLACES:]
        components.device_save("places", rows)
        st.rerun()


def place_label(p: dict) -> str:
    return ", ".join(x for x in (p.get("name"), p.get("admin2"), p.get("admin1"), p.get("country")) if x)


def place_picker(key: str, india_only: bool = False, default: dict | None = None, show_save: bool = True) -> dict | None:
    """Search a village, town or district (GeoNames, then OpenStreetMap), or type 'lat, lon', or pick a saved place.
    Returns {"name", "lat", "lon", "state", "district"} or None. The choice is kept for the session."""
    ss = st.session_state
    chosen = ss.get(f"{key}_place") or default
    mine = saved_places()
    if mine:
        names = [""] + [f"{p['name']}" for p in mine]
        pick = st.selectbox(t("place_saved"), names, key=f"{key}_saved", format_func=lambda s: s or "-")
        if pick:
            p = next(p for p in mine if p["name"] == pick)
            chosen = {"name": p["name"], "lat": p["lat"], "lon": p["lon"]}
    q = st.text_input(t("place_search"), key=f"{key}_q", max_chars=80, placeholder="Panvel / 18.99, 73.11")
    if q.strip():
        m = LATLON.match(q)
        if m:
            lat, lon = float(m.group(1)), float(m.group(2))
            if -90 <= lat <= 90 and -180 <= lon <= 180:
                chosen = {"name": f"{lat:.3f}, {lon:.3f}", "lat": lat, "lon": lon}
        else:
            hits = None
            cache = ss.setdefault("_geo_cache", {})
            ck = (q.strip().lower(), india_only)
            if ck in cache:
                hits = cache[ck]
            elif use_data():
                try:
                    hits = sources.geocode(q, 10, india_only)
                    cache[ck] = hits
                except Exception:  # noqa: BLE001
                    st.warning(t("place_down"))
            if hits:
                labels = [place_label(h) for h in hits]
                i = st.selectbox(t("place_pick"), range(len(hits)), format_func=lambda j: labels[j], key=f"{key}_pick")
                h = hits[i]
                chosen = {"name": h["name"] + (f", {h['admin1']}" if h.get("admin1") else ""), "lat": h["lat"], "lon": h["lon"]}
            elif hits == []:
                st.info(t("place_none"))
    if chosen:
        w = geo.locate(chosen["lat"], chosen["lon"])
        chosen = {**chosen, "state": w.state, "district": w.district, "in_india": w.in_india}
        ss[f"{key}_place"] = chosen
        where = ", ".join(x for x in (w.district, w.state) if x)
        st.markdown(f'<div class="ar-crumb"><b>{esc(chosen["name"])}</b>{" · " + esc(where) if where else ""} · '
                    f'{chosen["lat"]:.3f}, {chosen["lon"]:.3f}</div>', unsafe_allow_html=True)
        if show_save and not any(abs(p["lat"] - chosen["lat"]) < 1e-4 and abs(p["lon"] - chosen["lon"]) < 1e-4 for p in mine):
            if st.button(t("place_keep"), key=f"{key}_keep", icon=":material/bookmark_add:"):
                save_place(chosen)
    return chosen


# ------------------------------------------------------------------ chrome
def inject_css() -> None:
    scale = branding.TEXT_SIZES.get(st.session_state.get("text_size", "normal"), 1.0)
    st.markdown(branding.css(scale), unsafe_allow_html=True)
    if rtl():
        st.markdown(branding.rtl_css(), unsafe_allow_html=True)


def header() -> None:
    sos = f'<a class="hs-float hs-sosbtn" href="tel:112" title="{esc(t("sos"))}">112</a>'
    st.markdown(branding.header_html(t("tagline"), t("by")) + sos, unsafe_allow_html=True)


def footer() -> None:
    st.caption(t("disclaimer", date=content.checked()))
    st.markdown(branding.footer_html(datetime.now().year, t("rights")), unsafe_allow_html=True)


def services_html() -> str:
    on = llm.configured()
    out = []
    for name in llm.ORDER:
        state = f'<span class="on">{esc(t("ai_on"))}</span>' if on[name] else f'<span class="off">{esc(t("ai_no_key"))}</span>'
        out.append(f"{esc(llm.PROVIDER_LABELS[name])}: {state}")
    out.append(f"{esc(t('builtin'))}: <span class=\"on\">{esc(t('ai_on'))}</span>")
    store_kind = "Firestore" if isinstance(db(), store.FirestoreStore) else t("memory_store")
    out.append(f"{esc(t('storage'))}: <b>{esc(store_kind)}</b>")
    return '<div class="hs-status">' + "<br>".join(out) + "</div>"


def sidebar() -> None:
    with st.sidebar:
        st.segmented_control(t("ui_language"), list(i18n.LANGUAGES), key="lang", format_func=i18n.LANGUAGES.get, required=True)
        st.segmented_control(t("text_size"), list(branding.TEXT_SIZES), key="text_size", format_func=lambda k: t(f"size_{k}"),
                             required=True)
        st.divider()
        st.markdown(f"**{t('sb_help')}**")
        st.markdown(helpline_html(["112", "1078", "1070", "1077"]), unsafe_allow_html=True)
        st.divider()
        p = me()
        if signed_in():
            st.markdown(f"**{esc((p or {}).get('name') or google_name())}**")
            if p:
                st.caption(t(f"role_{p['role']}") + (f" · {p['state']}" if p.get("state") else ""))
            if st.button(t("sign_out"), icon=":material/logout:", width="stretch"):
                logout()
        else:
            login_button(key="login_sidebar")
            st.caption(t("signin_why"))
        with st.expander(t("ai_services")):
            st.markdown(services_html(), unsafe_allow_html=True)
        st.divider()
        if branding.IBTIDAA_LOGO.exists():
            st.image(str(branding.IBTIDAA_LOGO), width="stretch")
        st.caption(f"{APP_NAME} · Ibtidaa Tech")
