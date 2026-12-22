"""AapdaRadar: Live Disaster and Earthquake Radar - earthquakes, cyclones, floods, fires, heat, air and rivers for India,
from the whole country down to a village, with explained ML, aftershock forecasts and safety help. By Ibtidaa Tech.

Entry point for Streamlit:  streamlit run app.py
"""

from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent

st.set_page_config(
    page_title="AapdaRadar: Live Disaster and Earthquake Radar · Ibtidaa Tech",
    page_icon=str(ROOT / "assets" / "logo.png"),
    layout="wide",
    initial_sidebar_state="auto",
    menu_items={
        "About": "AapdaRadar by Ibtidaa Tech, From Beginning to Impact. https://ibtidaatech.com",
        "Report a bug": "mailto:ibtidaatech@gmail.com",
    },
)

from aapdaradar import branding, ui  # noqa: E402  (after set_page_config)

if branding.LOGO_PNG.exists():
    st.logo(str(branding.LOGO_PNG), link="https://ibtidaatech.com", size="large")

ui.keep_widget_state()
ui.inject_css()
t = ui.t
P = ui.PAGES


def page(key: str, icon: str, default: bool = False):
    return st.Page(P[key], title=t(f"nav_{key}"), icon=f":material/{icon}:", url_path=key, default=default)


pages = {
    t("sec_now"): [page("home", "radar", default=True), page("digest", "today"), page("quakes", "vibration"), page("alerts", "warning"),
                   page("india", "map"), page("near", "my_location"), page("weather", "thermostat"), page("tsunami", "tsunami")],
    t("sec_science"): [page("aftershocks", "ssid_chart"), page("trends", "query_stats"), page("history", "history")],
    t("sec_safe"): [page("safety", "health_and_safety"), page("prepare", "backpack"), page("relief", "volunteer_activism"),
                    page("report", "campaign")],
    t("sec_learn"): [page("past", "menu_book"), page("kids", "school")],
    t("sec_more"): [page("sitrep", "summarize"), page("lite", "signal_cellular_alt_1_bar"), page("impact", "insights"),
                    page("account", "manage_accounts"), page("feedback", "rate_review"), page("about", "info")],
}
if ui.is_admin():
    pages[t("sec_more")].append(page("admin", "admin_panel_settings"))

nav = st.navigation(pages, position="sidebar")
ui.sidebar()
ui.header()
nav.run()
ui.footer()
