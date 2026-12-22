"""The AI explainer. It explains an earthquake, an alert or a place's risks in plain English, Hindi or Urdu, and answers
safety questions. The facts always come from AapdaRadar's own numbers and checked guides; the AI only words them.
When every free AI is down, built-in explanations answer instead. It never predicts earthquakes."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import content, geo, llm, seismo

DEV = re.compile(r"[\u0900-\u097F]")
ARABIC = re.compile(r"[\u0600-\u06FF]")
DISTRESS = re.compile(r"\b(kill myself|suicide|want to die|end my life|no reason to live)\b|आत्महत्या|मरना चाहता|मरना चाहती|"
                      r"जान दे दूँ|خودکشی|مرنا چاہتا|مرنا چاہتی", re.I)
EMERGENCY = re.compile(r"\b(trapped|stuck under|collapsed on|drowning|on fire|can't breathe|cannot breathe|bleeding badly)\b|"
                       r"फँस|दब गए|डूब|आग लग|پھنس|دب گئے|ڈوب|آگ لگ", re.I)
PREDICT = re.compile(r"\b(predict|prediction|when will|next big|forecast the next)\b|भविष्यवाणी|कब आएगा|پیشگوئی|کب آئے گا", re.I)


@dataclass
class Answer:
    text: str
    provider: str = "rules"
    crisis: bool = False
    emergency: bool = False
    notes: list[str] = field(default_factory=list)


def lang_ok(text: str, lang: str) -> bool:
    if lang == "hi":
        return bool(DEV.search(text))
    if lang == "ur":
        return bool(ARABIC.search(text))
    return not DEV.search(text) and not ARABIC.search(text)


LANG_NAME = {"en": "simple English", "hi": "simple Hindi (Devanagari script)", "ur": "simple Urdu (Urdu script)"}
SYSTEM = ("You are AapdaRadar's explainer for people in India. Explain in {lang}, in 4 to 7 short sentences, for a reader with no "
          "science background. Use ONLY the facts given; do not add numbers, places or claims that are not in them. Never "
          "predict earthquakes: nobody can. For danger, point to 112, the district control room 1077 and official sources "
          "(NCS, IMD, INCOIS, NDMA SACHET). No headings, no lists, no emojis.")


def _ai(facts: str, ask: str, lang: str, allow_cloud) -> llm.TextResult | None:
    if allow_cloud is False:
        return None
    res = llm.complete(SYSTEM.format(lang=LANG_NAME.get(lang, "simple English")), f"FACTS:\n{facts}\n\nTASK: {ask}",
                       accept=lambda t: len(t) > 60 and lang_ok(t, lang), max_tokens=450,
                       allow_cloud=allow_cloud if callable(allow_cloud) else None)
    return res if res and res.text else None


def crisis_text(lang: str) -> str:
    return {"en": "You matter, and you do not have to face this alone. Please call Tele-MANAS on 14416 now: it is free, private and "
                  "open day and night. If you are in danger right now, call 112.",
            "hi": "आप मायने रखते हैं, और आपको यह अकेले नहीं झेलना है। कृपया अभी टेली-मानस 14416 पर कॉल करें: यह मुफ़्त, निजी और दिन-रात "
                  "खुला है। अभी ख़तरे में हों तो 112 पर कॉल करें।",
            "ur": "آپ اہم ہیں، اور آپ کو یہ اکیلے نہیں سہنا۔ براہِ کرم ابھی ٹیلی مانس 14416 پر کال کریں: یہ مفت، نجی اور دن رات کھلا ہے۔ "
                  "ابھی خطرے میں ہوں تو 112 پر کال کریں۔"}[lang if lang in ("hi", "ur") else "en"]


def emergency_text(lang: str) -> str:
    return {"en": "Call 112 now. If someone is trapped, keep them calm, do not move heavy debris yourself if it may shift, and tell "
                  "rescuers exactly where they are. Tap on pipes or walls to signal.",
            "hi": "अभी 112 पर कॉल करें। कोई फँसा हो तो उसे शांत रखें, खिसक सकने वाला भारी मलबा ख़ुद न हटाएँ, और बचाव दल को सही जगह बताएँ। "
                  "संकेत के लिए पाइप या दीवार पर ठोकें।",
            "ur": "ابھی 112 پر کال کریں۔ کوئی پھنسا ہو تو اسے پرسکون رکھیں، کھسک سکنے والا بھاری ملبہ خود نہ ہٹائیں، اور امدادی ٹیم کو صحیح "
                  "جگہ بتائیں۔ اشارے کے لیے پائپ یا دیوار پر ٹھوکیں۔"}[lang if lang in ("hi", "ur") else "en"]


# ------------------------------------------------------------------ earthquakes
def quake_facts(q: dict, near: tuple[str, float, float] | None = None) -> dict:
    """Everything the explainer may say about one quake."""
    f = {"magnitude": q["mag"], "depth_km": round(q["depth"]), "place": q["place"], "time_utc": q["time"][:16].replace("T", " "),
         "energy": seismo.energy_text(seismo.energy_j(q["mag"])), "felt_up_to_km": seismo.felt_radius_km(q["mag"], q["depth"]),
         "strongest_shaking": seismo.mmi_label(seismo.mmi_at(q["mag"], 0, q["depth"])[0]), "tsunami": seismo.tsunami_risk(q),
         "sources": ", ".join(q.get("sources") or [q["source"]]), "depth_class": "deep" if q["depth"] >= 300 else
         "intermediate" if q["depth"] >= 70 else "shallow"}
    w = geo.locate(q["lat"], q["lon"])
    if w.in_india:
        f["in_india"] = f"{w.district or ''}, {w.state or ''}".strip(", ")
        f["seismic_zone"] = geo.zone_at(q["lat"], q["lon"])["zone"]
    if near:
        name, lat, lon = near
        d = geo.km(lat, lon, q["lat"], q["lon"])
        f["your_place"] = name
        f["distance_from_you_km"] = round(d)
        f["shaking_at_your_place"] = seismo.mmi_label(seismo.mmi_at(q["mag"], d, q["depth"])[0])
    if q["mag"] >= 5:
        fc = seismo.aftershock_forecast(q, [], None)
        row5 = next((r for r in fc["rows"] if r["mag"] == 5.0), None)
        if row5:
            f["chance_of_M5_aftershock_next_week"] = f"{row5['week'] * 100:.0f}%"
    if q.get("felt"):
        f["usgs_felt_reports"] = q["felt"]
    return f


def builtin_quake(f: dict, lang: str) -> str:
    depth = {"en": {"shallow": "shallow, so shaking above it is stronger", "intermediate": "of intermediate depth, so shaking spreads wider but weaker",
                    "deep": "very deep, so it is usually felt only lightly over a wide area"},
             "hi": {"shallow": "उथला है, इसलिए ठीक ऊपर झटके तेज़ होते हैं", "intermediate": "मध्यम गहराई का है, इसलिए झटके दूर तक पर हल्के फैलते हैं",
                    "deep": "बहुत गहरा है, इसलिए आम तौर पर बड़े इलाक़े में हल्का महसूस होता है"},
             "ur": {"shallow": "اتھلا ہے، اس لیے بالکل اوپر جھٹکے تیز ہوتے ہیں", "intermediate": "درمیانی گہرائی کا ہے، اس لیے جھٹکے دور تک مگر ہلکے پھیلتے ہیں",
                    "deep": "بہت گہرا ہے، اس لیے عام طور پر بڑے علاقے میں ہلکا محسوس ہوتا ہے"}}
    L = lang if lang in ("hi", "ur") else "en"
    parts = {"en": [f"A magnitude {f['magnitude']:.1f} earthquake struck {f['place']} at {f['time_utc']} UTC.",
                    f"It was {f['depth_km']} km deep: {depth['en'][f['depth_class']]}.",
                    f"It released about as much energy as {f['energy']}, and may have been felt up to about {f['felt_up_to_km']} km away.",
                    f"Near the centre the shaking may have reached {f['strongest_shaking']}."],
             "hi": [f"{f['place']} में {f['time_utc']} UTC पर परिमाण {f['magnitude']:.1f} का भूकंप आया।",
                    f"यह {f['depth_km']} किमी गहरा था: {depth['hi'][f['depth_class']]}।",
                    f"इसकी ऊर्जा लगभग {f['energy']} जितनी थी, और यह लगभग {f['felt_up_to_km']} किमी दूर तक महसूस हुआ हो सकता है।",
                    f"केंद्र के पास झटके {f['strongest_shaking']} तक पहुँचे हो सकते हैं।"],
             "ur": [f"{f['place']} میں {f['time_utc']} UTC پر شدت {f['magnitude']:.1f} کا زلزلہ آیا۔",
                    f"یہ {f['depth_km']} کلومیٹر گہرا تھا: {depth['ur'][f['depth_class']]}۔",
                    f"اس کی توانائی تقریباً {f['energy']} جتنی تھی، اور یہ تقریباً {f['felt_up_to_km']} کلومیٹر دور تک محسوس ہوا ہو سکتا ہے۔",
                    f"مرکز کے پاس جھٹکے {f['strongest_shaking']} تک پہنچے ہو سکتے ہیں۔"]}[L]
    if f.get("in_india"):
        parts.append({"en": f"It was in {f['in_india']}, seismic zone {f['seismic_zone']}.",
                      "hi": f"यह {f['in_india']} में था, भूकंपीय ज़ोन {f['seismic_zone']}।",
                      "ur": f"یہ {f['in_india']} میں تھا، زلزلہ زون {f['seismic_zone']}۔"}[L])
    if f.get("distance_from_you_km") is not None:
        parts.append({"en": f"It was {f['distance_from_you_km']} km from {f['your_place']}, where the estimated shaking is {f['shaking_at_your_place']}.",
                      "hi": f"यह {f['your_place']} से {f['distance_from_you_km']} किमी दूर था, जहाँ अनुमानित झटके {f['shaking_at_your_place']} हैं।",
                      "ur": f"یہ {f['your_place']} سے {f['distance_from_you_km']} کلومیٹر دور تھا، جہاں اندازاً جھٹکے {f['shaking_at_your_place']} ہیں۔"}[L])
    if f.get("chance_of_M5_aftershock_next_week"):
        parts.append({"en": f"The standard aftershock model gives about {f['chance_of_M5_aftershock_next_week']} chance of an M5+ aftershock in the next week; stay out of damaged buildings.",
                      "hi": f"मानक आफ़्टरशॉक मॉडल अगले हफ़्ते M5+ झटके की लगभग {f['chance_of_M5_aftershock_next_week']} संभावना देता है; क्षतिग्रस्त इमारतों से दूर रहें।",
                      "ur": f"معیاری آفٹر شاک ماڈل اگلے ہفتے M5+ جھٹکے کا تقریباً {f['chance_of_M5_aftershock_next_week']} امکان دیتا ہے؛ متاثرہ عمارتوں سے دور رہیں۔"}[L])
    if f["tsunami"] != "none":
        parts.append({"en": "Coastal areas should follow INCOIS and local official warnings; a tsunami flag is not a warning by itself.",
                      "hi": "तटीय इलाक़े INCOIS और स्थानीय आधिकारिक चेतावनी मानें; सुनामी निशान अपने आप में चेतावनी नहीं है।",
                      "ur": "ساحلی علاقے INCOIS اور مقامی سرکاری وارننگ مانیں؛ سونامی نشان بذات خود وارننگ نہیں ہے۔"}[L])
    return " ".join(parts)


def explain_quake(q: dict, lang: str = "en", near: tuple[str, float, float] | None = None, allow_cloud=True) -> Answer:
    f = quake_facts(q, near)
    facts = "\n".join(f"{k}: {v}" for k, v in f.items())
    res = _ai(facts, "Explain this earthquake: how strong it was, what the depth means, who may have felt it, and what to do now.", lang, allow_cloud)
    if res:
        return Answer(res.text.strip(), res.provider, notes=res.notes)
    return Answer(builtin_quake(f, lang), "rules", notes=res.notes if res else [])


# ------------------------------------------------------------------ alerts and places
LEVEL = {"red": ("red (high impact)", "लाल (भारी असर)", "سرخ (بھاری اثر)"), "orange": ("orange (medium impact)", "नारंगी (मध्यम असर)", "نارنجی (درمیانہ اثر)"),
         "green": ("green (low impact)", "हरा (कम असर)", "سبز (کم اثر)"), "yellow": ("yellow (be aware)", "पीला (सतर्क रहें)", "پیلا (ہوشیار رہیں)")}


def builtin_event(e: dict, lang: str) -> str:
    li = {"en": 0, "hi": 1, "ur": 2}.get(lang, 0)
    kind = content.kind_name(e["kind"], lang)
    lvl = LEVEL.get(e.get("level") or "", ("", "", ""))[li]
    g = content.guide_for(e["kind"])
    tip = content.tr(g["during"][0], lang) if g else ""
    src = {"gdacs": "GDACS", "eonet": "NASA EONET", "sachet": "NDMA SACHET"}.get(e["source"], e["source"])
    if li == 1:
        s = f"{kind}: {e['title']}." + (f" चेतावनी स्तर {lvl}।" if lvl else "") + (f" {e['severity']}।" if e.get("severity") else "") + f" स्रोत: {src}। {tip}"
    elif li == 2:
        s = f"{kind}: {e['title']}۔" + (f" وارننگ سطح {lvl}۔" if lvl else "") + (f" {e['severity']}۔" if e.get("severity") else "") + f" ذریعہ: {src}۔ {tip}"
    else:
        s = f"{kind}: {e['title']}." + (f" Alert level {lvl}." if lvl else "") + (f" {e['severity']}." if e.get("severity") else "") + f" Source: {src}. {tip}"
    return s.strip()


def explain_event(e: dict, lang: str = "en", allow_cloud=True) -> Answer:
    facts = "\n".join(f"{k}: {v}" for k, v in e.items() if k in ("kind", "title", "level", "country", "severity", "start", "end", "source") and v)
    g = content.guide_for(e["kind"])
    if g:
        facts += "\nsafety_steps: " + " | ".join(content.tr(x, "en") for x in g["during"][:3])
    res = _ai(facts, "Explain this alert: what is happening, how serious the alert level is, and what people nearby should do.", lang, allow_cloud)
    if res:
        return Answer(res.text.strip(), res.provider, notes=res.notes)
    return Answer(builtin_event(e, lang), "rules", notes=res.notes if res else [])


def explain_place(name: str, risks: list[tuple[str, str]], zone: dict | None, quakes_near: int, lang: str = "en", allow_cloud=True) -> Answer:
    facts = f"place: {name}\nweather_and_river_risks_next_days: {risks or 'none'}\nquakes_within_300km_last_30_days: {quakes_near}"
    if zone:
        facts += f"\nseismic_zone: {zone['zone']} ({zone['info']['en']}), nearest listed town {zone['town']}"
    res = _ai(facts, "Summarise the risks for this place this week and the one or two things to do.", lang, allow_cloud)
    if res:
        return Answer(res.text.strip(), res.provider, notes=res.notes)
    L = lang if lang in ("hi", "ur") else "en"
    names = ", ".join(content.kind_name(k, lang) for k, _ in risks)
    txt = {"en": f"{name}: " + (f"watch for {names} in the coming days. " if risks else "no weather or river warnings in the coming days. ")
                 + f"{quakes_near} earthquakes within 300 km in the last 30 days."
                 + (f" Seismic zone {zone['zone']}: {zone['info']['en'].lower()}." if zone else ""),
           "hi": f"{name}: " + (f"आने वाले दिनों में {names} पर नज़र रखें। " if risks else "आने वाले दिनों में मौसम या नदी की कोई चेतावनी नहीं। ")
                 + f"पिछले 30 दिनों में 300 किमी के अंदर {quakes_near} भूकंप।" + (f" भूकंपीय ज़ोन {zone['zone']}: {zone['info']['hi']}।" if zone else ""),
           "ur": f"{name}: " + (f"آنے والے دنوں میں {names} پر نظر رکھیں۔ " if risks else "آنے والے دنوں میں موسم یا دریا کی کوئی وارننگ نہیں۔ ")
                 + f"پچھلے 30 دنوں میں 300 کلومیٹر کے اندر {quakes_near} زلزلے۔" + (f" زلزلہ زون {zone['zone']}: {zone['info']['ur']}۔" if zone else "")}[L]
    return Answer(txt, "rules", notes=res.notes if res else [])


# ------------------------------------------------------------------ free questions
KEYWORDS = {"earthquake": r"earthquake|quake|tremor|भूकंप|झटक|زلزل|جھٹک", "tsunami": r"tsunami|सुनामी|سونامی",
            "cyclone": r"cyclone|storm|चक्रवात|तूफ़ान|طوفان", "flood": r"flood|बाढ़|سیلاب", "landslide": r"landslide|भूस्खलन|لینڈ سلائیڈ",
            "heatwave": r"heat|लू|गर्मी|گرمی|لو\b", "coldwave": r"cold|fog|शीत|ठंड|कोहरा|سردی|دھند", "lightning": r"lightning|thunder|बिजली|گرج|بجلی",
            "wildfire": r"fire|आग|آگ", "air": r"air|aqi|pollution|smog|प्रदूषण|हवा|آلودگی|ہوا", "drought": r"drought|सूखा|خشک"}


def ask(question: str, lang: str = "en", context: str = "", allow_cloud=True) -> Answer:
    q = " ".join((question or "").split())[:600]
    if DISTRESS.search(q):
        return Answer(crisis_text(lang), "rules", crisis=True)
    if EMERGENCY.search(q):
        return Answer(emergency_text(lang), "rules", emergency=True)
    gid = next((g for g, rx in KEYWORDS.items() if re.search(rx, q, re.I)), None)
    g = content.guide(gid) if gid else None
    facts = f"question: {q}\n{context}"
    if g:
        facts += "\nchecked_guide_before: " + " | ".join(content.tr(x, "en") for x in g["before"])
        facts += "\nchecked_guide_during: " + " | ".join(content.tr(x, "en") for x in g["during"])
        facts += "\nchecked_guide_after: " + " | ".join(content.tr(x, "en") for x in g["after"])
    if PREDICT.search(q):
        facts += "\nnote: earthquakes cannot be predicted by anyone; only long-term hazard (seismic zones) and aftershock chances are known."
    res = _ai(facts, "Answer the question using only these facts and the checked guide.", lang, allow_cloud)
    if res:
        return Answer(res.text.strip(), res.provider, notes=res.notes)
    L = lang if lang in ("hi", "ur") else "en"
    lines = []
    if PREDICT.search(q):
        lines.append({"en": "No one can predict when an earthquake will happen. Seismic zones show where strong shaking is more likely, and after a big quake the chance of aftershocks can be estimated.",
                      "hi": "कोई नहीं बता सकता कि भूकंप कब आएगा। भूकंपीय ज़ोन बताते हैं कि तेज़ झटके कहाँ ज़्यादा संभव हैं, और बड़े भूकंप के बाद आफ़्टरशॉक की संभावना का अनुमान लग सकता है।",
                      "ur": "کوئی نہیں بتا سکتا کہ زلزلہ کب آئے گا۔ زلزلہ زون بتاتے ہیں کہ تیز جھٹکے کہاں زیادہ ممکن ہیں، اور بڑے زلزلے کے بعد آفٹر شاک کے امکان کا اندازہ لگ سکتا ہے۔"}[L])
    if g:
        lines.append(content.tr(g["title"], lang) + ": " + " ".join(content.tr(x, lang) for x in g["during"][:2]))
    if not lines:
        lines.append({"en": "I can explain earthquakes, cyclones, floods, landslides, heat, cold, lightning, fires, bad air and drought, and what to do before, during and after each. Ask about one of these.",
                      "hi": "मैं भूकंप, चक्रवात, बाढ़, भूस्खलन, गर्मी, ठंड, बिजली, आग, ख़राब हवा और सूखे के बारे में, और हर एक से पहले, दौरान और बाद में क्या करें, बता सकता हूँ। इनमें से किसी के बारे में पूछें।",
                      "ur": "میں زلزلے، طوفان، سیلاب، لینڈ سلائیڈ، گرمی، سردی، بجلی، آگ، خراب ہوا اور خشک سالی کے بارے میں، اور ہر ایک سے پہلے، دوران اور بعد میں کیا کریں، بتا سکتا ہوں۔ ان میں سے کسی کے بارے میں پوچھیں۔"}[L])
    return Answer(" ".join(lines), "rules", notes=res.notes if res else [])
