from io import BytesIO
from pathlib import Path
from threading import Lock
from xml.sax.saxutils import escape, quoteattr

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer

from jobhunter.domain import display_skill
from jobhunter.models import Resume

_font_lock = Lock()


def render_pdf(resume: Resume) -> bytes:
    font, bold = "JobHunterDejaVu", "JobHunterDejaVuBold"
    with _font_lock:
        folder = Path(__file__).parents[1] / "resources/fonts"
        if font not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(font, str(folder / "DejaVuSans.ttf")))
        if bold not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(bold, str(folder / "DejaVuSans-Bold.ttf")))
        pdfmetrics.registerFontFamily(font, normal=font, bold=bold, italic=font, boldItalic=bold)
    if resume.templateVersion == "classic":
        return render_classic(resume)
    ink, muted, accent = colors.HexColor("#202b36"), colors.HexColor("#566574"), colors.HexColor("#244d66")
    body = ParagraphStyle("body", fontName=font, fontSize=10, leading=14.5, textColor=ink, spaceAfter=6)
    contact = ParagraphStyle("contact", parent=body, fontSize=9, leading=13, textColor=muted, spaceAfter=3)
    heading = ParagraphStyle(
        "heading",
        parent=body,
        fontName=bold,
        fontSize=10,
        leading=15,
        textColor=accent,
        spaceBefore=13,
        spaceAfter=6,
        keepWithNext=True,
    )
    name = ParagraphStyle("name", parent=body, fontName=bold, fontSize=23, leading=29, spaceAfter=7)
    objective = ParagraphStyle("objective", parent=body, fontName=bold, fontSize=11, leading=16)
    bullet = ParagraphStyle("bullet", parent=body, leftIndent=10, firstLineIndent=-8)
    output = BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=43,
        leftMargin=43,
        topMargin=38,
        bottomMargin=38,
        title="Currículo - " + resume.name,
        author=resume.name,
        allowSplitting=True,
    )

    def paragraph(value, style=body):
        return Paragraph(escape(value).replace("\n", "<br/>"), style)

    parts = [
        paragraph(resume.name, name),
        paragraph(" | ".join(value for value in [resume.city, resume.phone, resume.email] if value), contact),
    ]
    for link in resume.links:
        url = str(link)
        parts.append(
            Paragraph("<link href=" + quoteattr(url) + ' color="#244d66">' + escape(url) + "</link>", contact)
        )
    parts += [
        Spacer(1, 9),
        HRFlowable(width="100%", thickness=0.7, color=accent),
        Spacer(1, 12),
        paragraph(resume.targetTitle, objective),
    ]
    if resume.targetCompany:
        parts.append(paragraph("Oportunidade na " + resume.targetCompany, contact))
    sections = [
        ("RESUMO PROFISSIONAL", [resume.summary], False),
        ("HARD SKILLS", [", ".join(display_skill(skill) for skill in resume.skills)], False),
        ("FORMAÇÃO ACADÊMICA", [resume.education], False),
    ]
    if resume.experiences:
        sections += [("EXPERIÊNCIA", resume.experiences, True), ("PROJETOS", resume.projects, True)]
    else:
        sections += [("PROJETOS ACADÊMICOS E PESSOAIS", resume.projects, True)]
    sections += [
        ("CURSOS E CERTIFICAÇÕES", resume.certifications, True),
        ("IDIOMAS", resume.languages, True),
        ("SOFT SKILLS", [", ".join(resume.qualities)], False),
    ]
    for title, values, bullets in sections:
        values = [value for value in values if value.strip()]
        if not values:
            continue
        parts.append(paragraph(title, heading))
        if title == "HARD SKILLS":
            groups = [
                ("Linguagens e dados", {"java", "python", "sql", "html", "css", "javascript"}),
                ("Frameworks", {"spring", "spring boot", "django"}),
                ("Ferramentas e infraestrutura", {"docker", "git", "github", "linux", "aws"}),
                (
                    "Arquitetura",
                    {
                        "arquitetura de software",
                        "design patterns",
                        "solid",
                        "microsservicos",
                        "arquitetura monolitica",
                    },
                ),
            ]
            from jobhunter.domain import normalize

            remaining = list(resume.skills)
            for label, known in groups:
                matches = [skill for skill in remaining if normalize(display_skill(skill)) in known]
                if matches:
                    parts.append(
                        Paragraph(
                            "<b>"
                            + label
                            + ":</b> "
                            + escape(", ".join(display_skill(skill) for skill in matches)),
                            body,
                        )
                    )
                    remaining = [skill for skill in remaining if skill not in matches]
            if remaining:
                parts.append(paragraph(", ".join(display_skill(skill) for skill in remaining)))
            continue
        for value in values:
            if title.startswith("PROJETOS") and "\n" in value:
                first, rest = value.split("\n", 1)
                parts.append(
                    Paragraph("<b>" + escape(first) + "</b><br/>" + escape(rest).replace("\n", "<br/>"), body)
                )
                continue
            parts.append(paragraph(("- " if bullets else "") + value, bullet if bullets else body))

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont(font, 8)
        canvas.setFillColor(muted)
        canvas.drawRightString(A4[0] - 43, 22, str(doc.page))
        canvas.restoreState()

    document.build(parts, onFirstPage=footer, onLaterPages=footer)
    return output.getvalue()


def render_classic(resume: Resume) -> bytes:
    """Keep the presentation of historic/sent snapshots unchanged."""
    font = "JobHunterDejaVu"
    body = ParagraphStyle("body", fontName=font, fontSize=10, leading=15, spaceAfter=8)
    heading = ParagraphStyle(
        "heading", parent=body, fontSize=13, leading=18, textColor=colors.HexColor("#286b56"), spaceBefore=12
    )
    name = ParagraphStyle("name", parent=heading, fontSize=21, leading=27)
    output = BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=45,
        leftMargin=45,
        topMargin=40,
        bottomMargin=40,
        title="Currículo — " + resume.name,
        author=resume.name,
    )
    parts = [
        Paragraph(escape(resume.name), name),
        Paragraph(escape(resume.targetTitle), heading),
        Paragraph(escape(" | ".join([resume.email, resume.phone, resume.city])), body),
        Spacer(1, 10),
    ]
    sections = [
        ("Formação", [resume.education]),
        ("Habilidades", [", ".join(resume.skills)]),
        ("Qualidades", [", ".join(resume.qualities)]),
        ("Experiências", resume.experiences),
        ("Projetos", resume.projects),
        ("Certificações", resume.certifications),
    ]
    for title, values in sections:
        if any(values):
            parts.append(Paragraph(title, heading))
            parts.extend(Paragraph(escape(value).replace("\n", "<br/>"), body) for value in values if value)
    document.build(parts)
    return output.getvalue()
