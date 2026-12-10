from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from jobhunter.models import Resume


def render_pdf(resume: Resume) -> bytes:
    font = "JobHunterDejaVu"
    if font not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(font, str(Path(__file__).parents[1] / "resources/fonts/DejaVuSans.ttf")))
    body = ParagraphStyle("body", fontName=font, fontSize=10, leading=15, spaceAfter=8)
    heading = ParagraphStyle("heading", parent=body, fontSize=13, leading=18, textColor=colors.HexColor("#286b56"), spaceBefore=12)
    name = ParagraphStyle("name", parent=heading, fontSize=21, leading=27)
    output = BytesIO()
    document = SimpleDocTemplate(output, pagesize=A4, rightMargin=45, leftMargin=45, topMargin=40, bottomMargin=40,
                                 title="Currículo — " + resume.name, author=resume.name)
    parts = [Paragraph(escape(resume.name), name), Paragraph(escape(resume.targetTitle), heading),
             Paragraph(escape(" | ".join([resume.email, resume.phone, resume.city])), body), Spacer(1, 10)]
    sections = [("Formação", [resume.education]), ("Habilidades", [", ".join(resume.skills)]),
                ("Qualidades", [", ".join(resume.qualities)]), ("Experiências", resume.experiences),
                ("Projetos", resume.projects), ("Certificações", resume.certifications)]
    for title, values in sections:
        if any(values):
            parts.append(Paragraph(title, heading))
            parts.extend(Paragraph(escape(value).replace("\n", "<br/>"), body) for value in values if value)
    document.build(parts)
    return output.getvalue()
