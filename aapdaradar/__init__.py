"""AapdaRadar: India's Live Disaster and Earthquake Radar - earthquakes, cyclones, floods, fires, heat, air and rivers,
from the whole of India down to your village, with explained ML, aftershock forecasts and safety help.
A product of Ibtidaa Tech."""

from pathlib import Path

APP_NAME = "AapdaRadar"
APP_FULL = "AapdaRadar: Live Disaster and Earthquake Radar"
APP_VERSION = "1.0.0"
APP_URL = "https://aapdaradar.streamlit.app"
REPO_URL = "https://github.com/khurramrashidd/AapdaRadar"
OLD_REPO = "https://github.com/khurramrashidd/geo-ai-disaster-pipeline"

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONTS = ASSETS / "fonts"
DATA = ROOT / "data"

COMPANY = {
    "name": "Ibtidaa Tech",
    "tagline": "From Beginning to Impact",
    "mission": "Ibtidaa Tech builds sustainable, AI-powered products as a service, turning meaningful ideas into real-world impact.",
    "website": "https://ibtidaatech.com",
    "email": "ibtidaatech@gmail.com",
    "linkedin": "https://www.linkedin.com/company/ibtidaatech/",
    "youtube": "https://www.youtube.com/@IbtidaaTech",
    "instagram": "https://www.instagram.com/ibtidaatech/",
    "whatsapp": "https://whatsapp.com/channel/0029Vb6R2Pq0wajovObeUw1d",
}
AUTHOR = {"name": "Khurram Rashid", "github": "https://github.com/khurramrashidd",
          "linkedin": "https://www.linkedin.com/in/khurramrashidd"}
SISTER_APPS = {"MausamIQ": "https://mausamiq.streamlit.app", "SolarDost": "https://solardost.streamlit.app",
               "Hausla": "https://hausla.streamlit.app", "PashuDost": "https://pashudost.streamlit.app",
               "SehatDost": "https://three-goodhealthhub.onrender.com"}
CHECKED = "22 December 2026"
