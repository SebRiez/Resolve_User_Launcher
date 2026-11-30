"""Erzeugt aus docs/ZUSAMMENFASSUNG.md und docs/SUMMARY.md die PDFs (gleicher Name, .pdf).
Braucht reportlab (nicht in requirements.txt): pip install reportlab
Aufruf: python docs/make_pdf.py
Versteht nur das Markdown, das in den beiden Dateien vorkommt: #/## Überschriften, Absätze,
Aufzählungen mit "- ", **fett**, *kursiv*, `Code`."""
import re
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer

DOCS = Path(__file__).resolve().parent
ACCENT = colors.HexColor("#0f6b66")
TEXT = colors.HexColor("#1f2328")
MUTED = colors.HexColor("#57606a")


def register_fonts() -> tuple[str, str]:
    """Arial (macOS/Windows) bzw. DejaVu für Umlaute; sonst Helvetica."""
    candidates = [
        ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
         "/System/Library/Fonts/Supplemental/Arial Italic.ttf", "/System/Library/Fonts/Supplemental/Arial Bold Italic.ttf"),
        ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/ariali.ttf", "C:/Windows/Fonts/arialbi.ttf"),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-BoldOblique.ttf"),
    ]
    for reg, bold, ital, boldital in candidates:
        if all(Path(p).exists() for p in (reg, bold, ital, boldital)):
            pdfmetrics.registerFont(TTFont("Body", reg))
            pdfmetrics.registerFont(TTFont("Body-Bold", bold))
            pdfmetrics.registerFont(TTFont("Body-Italic", ital))
            pdfmetrics.registerFont(TTFont("Body-BoldItalic", boldital))
            pdfmetrics.registerFontFamily("Body", normal="Body", bold="Body-Bold",
                                          italic="Body-Italic", boldItalic="Body-BoldItalic")
            return "Body", "Body-Bold"
    return "Helvetica", "Helvetica-Bold"


def inline(text: str) -> str:
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"`([^`]+)`", r'<font face="Courier" size="9">\1</font>', text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<![\w*])\*([^*]+)\*(?![\w*])", r"<i>\1</i>", text)
    return text


def build(md: Path) -> Path:
    body, bold = register_fonts()
    st = {
        "h1": ParagraphStyle("h1", fontName=bold, fontSize=20, leading=24, textColor=ACCENT, spaceAfter=4),
        "meta": ParagraphStyle("meta", fontName=body, fontSize=9, leading=12, textColor=MUTED, spaceAfter=10),
        "h2": ParagraphStyle("h2", fontName=bold, fontSize=13, leading=16, textColor=ACCENT,
                             spaceBefore=12, spaceAfter=5),
        "p": ParagraphStyle("p", fontName=body, fontSize=10, leading=14, textColor=TEXT,
                            alignment=TA_LEFT, spaceAfter=6),
        "lead": ParagraphStyle("lead", fontName=body, fontSize=10, leading=14, textColor=TEXT,
                               spaceBefore=4, spaceAfter=4, keepWithNext=True),
        "li": ParagraphStyle("li", fontName=body, fontSize=10, leading=14, textColor=TEXT),
    }
    story, bullets, para = [], [], []

    def flush_para():
        if para:
            text = " ".join(para)
            lead = re.fullmatch(r"\*\*[^*]+\*\*", text) is not None        # Zwischenzeile wie "**Abgesichert:**"
            story.append(Paragraph(inline(text), st["lead" if lead else "p"]))
            para.clear()

    def flush_bullets():
        if bullets:
            items = [ListItem(Paragraph(inline(b), st["li"]), leftIndent=12, value="•") for b in bullets]
            story.append(ListFlowable(items, bulletType="bullet", start="•", leftIndent=12,
                                      bulletColor=ACCENT, spaceAfter=6))
            bullets.clear()

    lines = md.read_text(encoding="utf-8").splitlines()
    first_meta = True
    for line in lines:
        s = line.rstrip()
        if s.startswith("# "):
            flush_para(); flush_bullets()
            story.append(Paragraph(inline(s[2:]), st["h1"]))
        elif s.startswith("## "):
            flush_para(); flush_bullets()
            story.append(Paragraph(inline(s[3:]), st["h2"]))
        elif s.startswith("- "):
            flush_para()
            bullets.append(s[2:])
        elif s.startswith("  ") and bullets and s.strip():
            bullets[-1] += " " + s.strip()                   # Fortsetzungszeile einer Aufzählung
        elif not s.strip():
            flush_para(); flush_bullets()
        else:
            flush_bullets()
            if first_meta and story and len(story) == 1:     # Zeile direkt unter dem Titel
                story.append(Paragraph(inline(s), st["meta"]))
                first_meta = False
            else:
                para.append(s.strip())
    flush_para(); flush_bullets()

    out = md.with_suffix(".pdf")
    title = lines[0].lstrip("# ").strip()

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont(body, 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(20 * mm, 12 * mm, title)
        canvas.drawRightString(A4[0] - 20 * mm, 12 * mm, str(doc.page))
        canvas.restoreState()

    doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                            topMargin=18 * mm, bottomMargin=20 * mm, title=title, author="aufSchnitt")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return out


if __name__ == "__main__":
    for name in sys.argv[1:] or ["ZUSAMMENFASSUNG.md", "SUMMARY.md"]:
        print("geschrieben:", build(DOCS / name))
