"""Printable PDFs and images with Ibtidaa Tech branding: situation report, family emergency plan, and shareable alert
cards (PDF, and PNG for WhatsApp via PyMuPDF). fpdf2 with HarfBuzz shaping and Noto fonts, so Hindi and right-to-left
Urdu print correctly."""

from __future__ import annotations

from datetime import date

from fpdf import FPDF

from . import APP_FULL, APP_URL, ASSETS, COMPANY, FONTS

NAVY = (15, 71, 132)
AMBER = (242, 169, 59)
INK = (20, 35, 31)
MUTED = (91, 107, 122)
FONT_FILES = {
    "Latin": ("NotoSans-Regular.ttf", "NotoSans-Bold.ttf"),
    "Deva": ("NotoSansDevanagari-Regular.ttf", "NotoSansDevanagari-Bold.ttf"),
    "Arab": ("NotoNaskhArabic-Regular.ttf", "NotoNaskhArabic-Bold.ttf"),
}


def has_arabic(text: str) -> bool:
    return any("\u0600" <= ch <= "\u06ff" or "\ufb50" <= ch <= "\ufeff" for ch in text or "")


def family(text: str) -> str:
    if has_arabic(text):
        return "Arab"
    if any("\u0900" <= ch <= "\u097f" for ch in text or ""):
        return "Deva"
    return "Latin"


class Doc(FPDF):
    def __init__(self):
        super().__init__(orientation="P", unit="mm", format="A4")
        for fam, (reg, bold) in FONT_FILES.items():
            self.add_font(fam, "", str(FONTS / reg))
            self.add_font(fam, "B", str(FONTS / bold))
        self.set_fallback_fonts(["Latin", "Deva", "Arab"], exact_match=False)
        self.set_auto_page_break(True, margin=20)
        self.set_margins(18, 22, 18)

    def header(self):
        self.set_fill_color(*NAVY)
        self.rect(0, 0, self.w, 9, "F")
        self.set_fill_color(*AMBER)
        self.rect(0, 9, self.w, 1.1, "F")

    def footer(self):
        self.set_y(-14)
        self.set_text_shaping(False)
        self.set_font("Latin", "", 7.5)
        self.set_text_color(*MUTED)
        self.cell(0, 5, f"{APP_FULL} by {COMPANY['name']} · {APP_URL} · Follow official warnings (NDMA, IMD, NCS, INCOIS).",
                  align="C")

    def para(self, text: str, size: float = 10.5, bold: bool = False, color=INK, gap: float = 1.5):
        for line in (text or "").split("\n"):
            rtl = has_arabic(line)
            self.set_text_shaping(True, direction="rtl" if rtl else "ltr")
            self.set_font(family(line), "B" if bold else "", size)
            self.set_text_color(*color)
            self.multi_cell(self.epw, size * 0.52, line or " ", align="R" if rtl else "L", new_x="LMARGIN", new_y="NEXT")
        self.ln(gap)


def document(title: str, body: str, kind: str = "letter") -> bytes:
    """A one- or two-page PDF. `kind` is 'letter' or 'plan' (headings in capitals become bold)."""
    pdf = Doc()
    pdf.add_page()
    logo = ASSETS / "logo.png"
    if logo.exists():
        pdf.image(str(logo), x=pdf.w - 18 - 14, y=14, w=14, h=14)
    pdf.set_y(16)
    pdf.para(title, size=13, bold=True, color=NAVY, gap=0.5)
    pdf.para(date.today().strftime("%d %B %Y"), size=8.5, color=MUTED, gap=4)
    if kind in ("resume", "plan"):
        for block in body.split("\n\n"):
            lines = block.split("\n")
            head = lines[0].strip()
            if head.isupper() and len(head) < 30:
                pdf.para(head, size=10.5, bold=True, color=NAVY, gap=0.3)
                pdf.para("\n".join(lines[1:]), size=10, gap=2.5)
            else:
                pdf.para(block, size=10, gap=2.5)
    else:
        pdf.para(body, size=10.5, gap=2)
    return bytes(pdf.output())


def _table(pdf: Doc, rows: list[tuple[str, str]], w1: float = 55) -> None:
    for k, v in rows:
        y = pdf.get_y()
        pdf.set_text_shaping(True, direction="rtl" if has_arabic(k + str(v)) else "ltr")
        pdf.set_font(family(k), "B", 9.5)
        pdf.set_text_color(*MUTED)
        pdf.multi_cell(w1, 5.2, k, new_x="RIGHT", new_y="TOP")
        pdf.set_xy(pdf.l_margin + w1, y)
        pdf.set_font(family(str(v)), "", 10)
        pdf.set_text_color(*INK)
        pdf.multi_cell(pdf.epw - w1, 5.2, str(v) if v not in (None, "") else "-", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(0.6)


def _grid(pdf: Doc, header: list[str], rows: list[list[str]], widths: list[float]) -> None:
    """A simple table with a header row."""
    pdf.set_fill_color(234, 240, 248)
    for cells, head in [(header, True)] + [(r, False) for r in rows]:
        y = pdf.get_y()
        if y > pdf.h - 30:
            pdf.add_page()
            y = pdf.get_y()
        x = pdf.l_margin
        h = 5.4
        for txt, w in zip(cells, widths, strict=False):
            txt = str(txt if txt not in (None, "") else "-")
            pdf.set_text_shaping(True, direction="rtl" if has_arabic(txt) else "ltr")
            pdf.set_font(family(txt), "B" if head else "", 8.6)
            pdf.set_text_color(*(NAVY if head else INK))
            pdf.set_xy(x, y)
            pdf.multi_cell(w, h, txt[:90], fill=head, new_x="RIGHT", new_y="TOP", max_line_height=h)
            x += w
        pdf.set_y(y + h + 0.6)


def _title(pdf: Doc, title: str, subtitle: str = "") -> None:
    logo = ASSETS / "logo.png"
    if logo.exists():
        pdf.image(str(logo), x=pdf.w - 18 - 14, y=14, w=14, h=14)
    pdf.set_y(16)
    pdf.para(title, size=14, bold=True, color=NAVY, gap=0.5)
    pdf.para(subtitle or date.today().strftime("%d %B %Y"), size=8.5, color=MUTED, gap=4)


def sitrep(title: str, subtitle: str, sections: list[dict]) -> bytes:
    """Situation report. Each section: {"heading", "text"?, "rows"? (key, value), "table"? {"header", "rows", "widths"}}."""
    pdf = Doc()
    pdf.add_page()
    _title(pdf, title, subtitle)
    for sec in sections:
        if pdf.get_y() > pdf.h - 45:
            pdf.add_page()
        pdf.para(sec["heading"], size=11, bold=True, color=NAVY, gap=1)
        if sec.get("text"):
            pdf.para(sec["text"], size=9.8, gap=2)
        if sec.get("rows"):
            _table(pdf, sec["rows"])
        if sec.get("table"):
            t = sec["table"]
            _grid(pdf, t["header"], t["rows"], t["widths"])
        pdf.ln(2.5)
    return bytes(pdf.output())


def plan(title: str, rows: list[tuple[str, str]], kit_title: str, kit: list[tuple[str, bool]], numbers: list[tuple[str, str]],
         numbers_title: str) -> bytes:
    """Family emergency plan with the kit checklist and emergency numbers, to print and stick on the fridge."""
    pdf = Doc()
    pdf.add_page()
    _title(pdf, title)
    _table(pdf, rows)
    pdf.ln(2)
    pdf.para(kit_title, size=11, bold=True, color=NAVY, gap=1)
    for name, done in kit:
        pdf.para(("[x] " if done else "[  ] ") + name, size=9.6, gap=0.2)
    pdf.ln(2)
    pdf.para(numbers_title, size=11, bold=True, color=NAVY, gap=1)
    _table(pdf, numbers, w1=35)
    return bytes(pdf.output())


LEVEL_COLORS = {"red": (198, 40, 40), "orange": (239, 108, 0), "yellow": (249, 168, 37), "green": (46, 125, 50), None: NAVY}


def alert_card(kind: str, headline: str, lines: list[str], level: str | None, footer: str) -> bytes:
    """A small landscape card (about 1200 x 630 px when rendered) for sharing one alert or quake."""
    pdf = Doc()
    pdf.header = lambda: None
    pdf.footer = lambda: None
    pdf.set_auto_page_break(False)
    pdf.add_page(format=(127, 241.3), orientation="L")  # 1.91:1, like a link preview
    col = LEVEL_COLORS.get(level, NAVY)
    pdf.set_fill_color(*col)
    pdf.rect(0, 0, pdf.w, 22, "F")
    pdf.set_fill_color(*AMBER)
    pdf.rect(0, 22, pdf.w, 1.4, "F")
    logo = ASSETS / "logo.png"
    if logo.exists():
        pdf.image(str(logo), x=8, y=4, w=14, h=14)
    pdf.set_xy(26, 5)
    pdf.set_text_shaping(True, direction="rtl" if has_arabic(kind) else "ltr")
    pdf.set_font(family(kind), "B", 17)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(pdf.w - 34, 12, kind, align="R" if has_arabic(kind) else "L")
    pdf.set_xy(10, 30)
    pdf.set_left_margin(10)
    pdf.set_right_margin(10)
    pdf.para(headline, size=22, bold=True, color=INK, gap=4)
    for ln in lines[:6]:
        pdf.para(ln, size=14.5, color=INK, gap=1.6)
    pdf.set_xy(10, pdf.h - 14)
    pdf.set_text_shaping(True, direction="rtl" if has_arabic(footer) else "ltr")
    pdf.set_font(family(footer), "", 9.5)
    pdf.set_text_color(*MUTED)
    pdf.cell(pdf.w - 20, 6, footer, align="R" if has_arabic(footer) else "L")
    return bytes(pdf.output())


def to_png(pdf_bytes: bytes, width_px: int = 1200) -> bytes | None:
    """First page of a PDF as PNG (PyMuPDF). None if PyMuPDF is missing."""
    try:
        import pymupdf
    except ImportError:
        return None
    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    page = doc[0]
    zoom = width_px / page.rect.width
    return page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False).tobytes("png")
