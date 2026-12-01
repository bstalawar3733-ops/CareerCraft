"""Create the resume PDF with ReportLab (three layouts: classic, modern, compact)."""
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from services.resume_service import bullets

NAVY = colors.HexColor("#14213d")
ACCENT = colors.HexColor("#3b5bdb")
GREY = colors.HexColor("#555b6e")
LINE = colors.HexColor("#c9d0de")


def esc(text):
    """Escape for ReportLab and replace characters the built-in fonts cannot draw."""
    text = (text or "").encode("cp1252", errors="replace").decode("cp1252")
    return escape(text)


def _styles(theme):
    f, fb, fi = theme["font"], theme["bold"], theme["italic"]
    size = theme["size"]
    s = {
        "body": ParagraphStyle("body", fontName=f, fontSize=size, leading=size + 3, textColor=colors.black),
        "small": ParagraphStyle("small", fontName=f, fontSize=size - 1, leading=size + 2, textColor=GREY),
        "bold": ParagraphStyle("bold", fontName=fb, fontSize=size + 0.5, leading=size + 3.5, textColor=colors.black),
        "right": ParagraphStyle("right", fontName=f, fontSize=size - 0.5, leading=size + 3, textColor=GREY, alignment=TA_RIGHT),
        "bullet": ParagraphStyle("bullet", fontName=f, fontSize=size, leading=size + 3,
                                 leftIndent=11, bulletIndent=2, bulletFontName=f),
        "name": ParagraphStyle("name", fontName=fb, fontSize=theme["name_size"], leading=theme["name_size"] + 4,
                               textColor=theme["name_color"], alignment=theme["name_align"]),
        "contact": ParagraphStyle("contact", fontName=f, fontSize=size - 0.5, leading=size + 3,
                                  textColor=GREY, alignment=theme["name_align"]),
        "heading": ParagraphStyle("heading", fontName=fb, fontSize=size + 1.5, leading=size + 5,
                                  textColor=theme["heading_color"], spaceBefore=theme["gap"], spaceAfter=1),
        "italic": ParagraphStyle("italic", fontName=fi, fontSize=size - 0.5, leading=size + 2.5, textColor=GREY),
    }
    return s


THEMES = {
    "classic": dict(font="Times-Roman", bold="Times-Bold", italic="Times-Italic", size=10.5,
                    name_size=22, name_color=NAVY, name_align=TA_CENTER, heading_color=NAVY,
                    gap=9, rule=NAVY, rule_width=0.8, upper=True),
    "modern": dict(font="Helvetica", bold="Helvetica-Bold", italic="Helvetica-Oblique", size=9.5,
                   name_size=24, name_color=ACCENT, name_align=0, heading_color=ACCENT,
                   gap=9, rule=ACCENT, rule_width=1.2, upper=False),
    "compact": dict(font="Helvetica", bold="Helvetica-Bold", italic="Helvetica-Oblique", size=8.8,
                    name_size=19, name_color=NAVY, name_align=0, heading_color=NAVY,
                    gap=5, rule=LINE, rule_width=0.6, upper=False),
}


def _contact_line(data):
    parts = [data["email"], data["phone"], data["location"], data["linkedin"], data["github"]]
    return "  |  ".join(esc(p) for p in parts if p)


def _entry_blocks(data, st):
    """Return [(section title, [flowables or row-lists])]. Each entry is one list of flowables."""
    sections = []

    def two_col(left, right, width):
        t = Table([[Paragraph(left, st["bold"]), Paragraph(esc(right), st["right"])]],
                  colWidths=[width * 0.72, width * 0.28])
        t.hAlign = "LEFT"
        t.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                               ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                               ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        return t

    def bullet_list(text):
        return [Paragraph(esc(line), st["bullet"], bulletText="\u2022") for line in bullets(text)]

    W = st["_width"]
    if data["summary"]:
        sections.append(("Summary", [[Paragraph(esc(data["summary"]), st["body"])]]))
    if data["education"]:
        entries = []
        for e in data["education"]:
            title = esc(e["degree"] + (f", {e['field_of_study']}" if e["field_of_study"] else ""))
            years = " - ".join(x for x in (e["start_year"], e["end_year"]) if x)
            line2 = e["institution"] + (f"  |  Grade: {e['grade']}" if e["grade"] else "")
            entries.append([two_col(title, years, W), Paragraph(esc(line2), st["small"])])
        sections.append(("Education", entries))
    skills = []
    if data["technical_skills"]:
        skills.append(Paragraph("<b>Technical:</b> " + esc(", ".join(data["technical_skills"])), st["body"]))
    if data["soft_skills"]:
        skills.append(Paragraph("<b>Soft skills:</b> " + esc(", ".join(data["soft_skills"])), st["body"]))
    if skills:
        sections.append(("Skills", [skills]))
    if data["projects"]:
        entries = []
        for p in data["projects"]:
            head = esc(p["title"]) + (f"  <font name='{st['_italic']}' color='#555b6e'>({esc(p['tech_stack'])})</font>"
                                      if p["tech_stack"] else "")
            block = [Paragraph(head, st["bold"])]
            if p["link"]:
                block.append(Paragraph(esc(p["link"]), st["small"]))
            entries.append(block + bullet_list(p["description"]))
        sections.append(("Projects", entries))
    for key, title in (("internships", "Internships"), ("experience", "Work Experience")):
        if data[key]:
            entries = []
            for w in data[key]:
                entries.append([two_col(esc(w["role"]) + " - " + esc(w["company"]), w["duration"], W)]
                               + bullet_list(w["description"]))
            sections.append((title, entries))
    if data["certifications"]:
        entries = []
        for c in data["certifications"]:
            text = c["name"] + (f" - {c['issuer']}" if c["issuer"] else "") + (f" ({c['year']})" if c["year"] else "")
            entries.append([Paragraph(esc(text), st["bullet"], bulletText="\u2022")])
        sections.append(("Certifications", entries))
    if data["achievements"]:
        sections.append(("Achievements", [[Paragraph(esc(a), st["bullet"], bulletText="\u2022")]
                                          for a in data["achievements"]]))
    if data["languages"]:
        sections.append(("Languages", [[Paragraph(esc(", ".join(data["languages"])), st["body"])]]))
    return sections


def _heading(title, st, theme):
    text = title.upper() if theme["upper"] else title
    return [Paragraph(esc(text), st["heading"]),
            HRFlowable(width="100%", thickness=theme["rule_width"], color=theme["rule"],
                       spaceBefore=0, spaceAfter=4)]


def build_pdf(data, template="classic"):
    """Return the resume as PDF bytes."""
    theme = THEMES.get(template, THEMES["classic"])
    compact = template == "compact"
    margin = 14 * mm if compact else 18 * mm
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=margin, rightMargin=margin,
                            topMargin=margin, bottomMargin=margin,
                            title=f"{data['full_name']} - Resume", author=data["full_name"])
    width = A4[0] - 2 * margin
    st = _styles(theme)
    st["_width"] = width - 12 - (36 * mm if compact else 0)
    st["_italic"] = theme["italic"]

    story = [Paragraph(esc(data["full_name"]), st["name"])]
    contact = _contact_line(data)
    if contact:
        story.append(Paragraph(contact, st["contact"]))
    story.append(Spacer(1, 3))

    for title, entries in _entry_blocks(data, st):
        if not compact:
            story.extend(_heading(title, st, theme))
            for entry in entries:
                story.extend(entry)
                story.append(Spacer(1, 3))
        else:
            rows = []
            for i, entry in enumerate(entries):
                label = Paragraph(esc(title), st["heading"]) if i == 0 else ""
                rows.append([label, entry])
            table = Table(rows, colWidths=[36 * mm, width - 12 - 36 * mm])
            table.hAlign = "LEFT"
            table.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 1),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LINEABOVE", (0, 0), (-1, 0), 0.6, LINE)]))
            story.append(table)
    doc.build(story)
    return buffer.getvalue()
