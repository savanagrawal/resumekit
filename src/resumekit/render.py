"""Render reviewed document content; no inference, job matching, or network calls."""

import hashlib
import json
import tempfile
from importlib.resources import files
from pathlib import Path
from unicodedata import category
from urllib.parse import urlsplit
from xml.sax.saxutils import escape, quoteattr

from pypdf import PdfReader
from reportlab import rl_config
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFError, TTFont
from reportlab.platypus import HRFlowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table


class _PageLimitError(ValueError):
    pass


def validate(data):
    """Validate the small document format before any files are written."""

    def text(value, label):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{label} must be a non-empty string")

    def texts(value, label):
        if not isinstance(value, list) or not value:
            raise ValueError(f"{label} must be a non-empty list")
        for item in value:
            text(item, label)

    def https(url):
        text(url, "link.url")
        parsed = urlsplit(url)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or any(char.isspace() for char in url)
        ):
            raise ValueError("Use a public HTTPS URL for each link")

    if (
        not isinstance(data, dict)
        or type(data.get("format_version")) is not int
        or data["format_version"] != 1
    ):
        raise ValueError("Expected document format_version 1")
    if not isinstance(data.get("fictional", False), bool):
        raise ValueError("fictional must be true or false")
    unknown = data.keys() - {"format_version", "fictional", "candidate", "resume", "letter"}
    if unknown:
        raise ValueError(f"Unknown top-level field(s): {', '.join(sorted(unknown))}")
    documents = [field for field in ("resume", "letter") if field in data]
    if not documents:
        raise ValueError("Include resume, letter, or both")
    fields = ("candidate", *documents)
    for field in fields:
        if not isinstance(data.get(field), dict):
            raise ValueError(f"{field} must be an object")
    candidate = data["candidate"]
    text(candidate.get("name"), "candidate.name")
    if "headline" in candidate:
        text(candidate["headline"], "candidate.headline")
    contacts = candidate.get("contact")
    if not isinstance(contacts, list) or not contacts:
        raise ValueError("candidate.contact must be a non-empty list")
    for contact in contacts:
        if isinstance(contact, dict):
            text(contact.get("label"), "contact.label")
            url = contact.get("url")
            if "@" not in contact["label"] or url != f"mailto:{contact['label']}":
                https(url)
        else:
            text(contact, "candidate.contact")
    if "resume" in data:
        text(data["resume"].get("summary"), "resume.summary")
        if "summary_title" in data["resume"]:
            text(data["resume"]["summary_title"], "resume.summary_title")
        sections = data["resume"].get("sections")
        if not isinstance(sections, list) or not sections:
            raise ValueError("resume.sections must be a non-empty list")
        for section in sections:
            if not isinstance(section, dict):
                raise ValueError("Each resume section must be an object")
            text(section.get("title"), "section.title")
            entries = section.get("entries")
            if not isinstance(entries, list) or not entries:
                raise ValueError("section.entries must be a non-empty list")
            for entry in entries:
                if not isinstance(entry, dict):
                    raise ValueError("Each section entry must be an object")
                text(entry.get("heading"), "entry.heading")
                for field in ("meta", "text", "dates", "detail"):
                    if field in entry:
                        text(entry[field], f"entry.{field}")
                if "heading_url" in entry:
                    https(entry["heading_url"])
                if "bullets" in entry:
                    texts(entry["bullets"], "entry.bullets")
                if "links" in entry:
                    if not isinstance(entry["links"], list):
                        raise ValueError("entry.links must be a list")
                    for link in entry["links"]:
                        if not isinstance(link, dict):
                            raise ValueError("Each link must have a label and URL")
                        text(link.get("label"), "link.label")
                        https(link.get("url"))
    if "letter" not in data:
        return
    for field in ("date", "subject", "salutation", "closing", "signature"):
        text(data["letter"].get(field), f"letter.{field}")
    for field in ("recipient", "paragraphs"):
        texts(data["letter"].get(field), f"letter.{field}")


def _styles(font, bold_font, shape, compact):
    theme = json.loads(files("resumekit").joinpath("templates/classic.json").read_text())
    if compact:
        theme.update(margin_pt=24, body_size_pt=9.5, body_leading_pt=10.8)
    if bold_font is not None and font is None:
        raise ValueError("A bold font requires a regular font")
    if shape and font is None:
        raise ValueError("Text shaping requires a custom font")

    regular, bold = "RK", "RK-Bold"
    if font is None:
        # ReportLab distributes these fonts and their licence.
        for name, filename in ((regular, "Vera.ttf"), (bold, "VeraBd.ttf")):
            if name not in pdfmetrics.getRegisteredFontNames():
                path = next(
                    (
                        Path(p) / filename
                        for p in rl_config.TTFSearchPath
                        if (Path(p) / filename).is_file()
                    ),
                    None,
                )
                if path is None:
                    raise ValueError(f"ReportLab bundled font not found: {filename}")
                pdfmetrics.registerFont(TTFont(name, str(path)))
    else:
        names = []
        for path in map(Path, (font, bold_font or font)):
            name = "RK-" + hashlib.sha256(path.read_bytes()).hexdigest()
            if name not in pdfmetrics.getRegisteredFontNames():
                try:
                    face = TTFont(name, str(path))
                except TTFError as error:
                    raise ValueError(f"Could not load TrueType font: {path.name}") from error
                pdfmetrics.registerFont(face)
            names.append(name)
        regular, bold = names
        if shape and not all(pdfmetrics.getFont(name).shapable for name in names):
            raise ValueError("Text shaping requires pip install '.[shaping]'")
    pdfmetrics.registerFontFamily(regular, normal=regular, bold=bold)
    body = ParagraphStyle(
        "body",
        fontName=regular,
        fontSize=theme["body_size_pt"],
        leading=theme["body_leading_pt"],
        textColor=colors.HexColor(theme["ink"]),
        spaceAfter=1 if compact else 3,
        splitLongWords=True,
        allowWidows=False,
        shaping=shape,
    )
    styles = {"body": body}
    options = {
        "name": dict(fontName=bold, fontSize=20, leading=24, alignment=TA_CENTER, spaceAfter=3),
        "headline": dict(fontSize=10.5, leading=13, alignment=TA_CENTER, spaceAfter=2),
        "contact": dict(
            fontSize=9, leading=13, textColor=colors.HexColor(theme["muted"]), spaceAfter=9
        ),
        "header-contact": dict(fontSize=9, leading=12, alignment=TA_CENTER, spaceAfter=7),
        "section": dict(
            fontName=bold,
            fontSize=10,
            leading=12,
            textColor=colors.HexColor(theme["accent"]),
            spaceBefore=8,
            spaceAfter=0,
            keepWithNext=True,
        ),
        "entry": dict(fontName=bold, spaceBefore=4, spaceAfter=2, keepWithNext=True),
        "meta": dict(
            fontSize=9,
            leading=11,
            textColor=colors.HexColor(theme["muted"]),
            spaceAfter=3,
            keepWithNext=True,
        ),
        "bullet": dict(leftIndent=10, firstLineIndent=-9, spaceAfter=2),
        "letter": dict(
            fontSize=theme["letter_size_pt"], leading=theme["letter_leading_pt"], spaceAfter=10
        ),
        "label": dict(
            fontSize=8,
            leading=11,
            alignment=TA_CENTER,
            textColor=colors.HexColor(theme["muted"]),
            spaceAfter=6,
        ),
    }
    if compact:
        options["name"].update(fontSize=18, leading=21, spaceAfter=1)
        options["header-contact"].update(fontSize=8.5, leading=10, spaceAfter=4)
        options["section"].update(fontSize=9.5, leading=10.5, spaceBefore=4)
        options["entry"].update(spaceBefore=0, spaceAfter=0)
        options["meta"].update(fontSize=8.5, leading=10, spaceAfter=0)
        options["bullet"].update(spaceAfter=0)
    options["dates"] = dict(
        alignment=TA_RIGHT,
        fontSize=8.5 if compact else 9,
        leading=10.8 if compact else 13.5,
        spaceAfter=0,
    )
    for name, values in options.items():
        styles[name] = ParagraphStyle(name, parent=body, **values)
    styles["closing"] = ParagraphStyle("closing", parent=styles["letter"], keepWithNext=True)
    return theme, styles


def render_documents(
    data, output_dir, paper="A4", *, font=None, bold_font=None, shape=False, one_page=False
):
    """Write the requested PDFs and extraction report; refuse existing exports."""
    validate(data)
    options = dict(font=font, bold_font=bold_font, shape=shape, one_page=one_page)
    try:
        return _render(data, output_dir, paper, compact=False, **options)
    except _PageLimitError:
        return _render(data, output_dir, paper, compact=True, **options)


def _render(data, output_dir, paper, *, font, bold_font, shape, one_page, compact):
    if paper not in ("A4", "Letter"):
        raise ValueError("paper must be A4 or Letter")
    theme, styles = _styles(font, bold_font, shape, compact)
    output_dir = Path(output_dir)
    names = ("resume.pdf", "cover-letter.pdf", "resume.txt", "cover-letter.txt", "manifest.json")
    if any((output_dir / name).exists() or (output_dir / name).is_symlink() for name in names):
        raise FileExistsError("Output already contains exports; use a new version directory")
    candidate = data["candidate"]

    def checked_text(value, style):
        # Vera lacks the nonbreaking hyphen. Use a standard hyphen there.
        glyphs = pdfmetrics.getFont(styles[style].fontName).face.charToGlyph
        if 0x2011 not in glyphs:
            value = value.replace("\u2011", "-")
        missing = sorted(
            {ord(char) for char in value if not char.isspace() and ord(char) not in glyphs}
        )
        if missing:
            codes = ", ".join(f"U+{code:04X}" for code in missing)
            raise ValueError(
                f"Selected font does not support {codes}. Use a font that covers the text."
            )
        return value

    def p(value, style="body"):
        return Paragraph(escape(checked_text(value, style)).replace("\n", "<br/>"), styles[style])

    def header():
        story = []
        if data.get("fictional", False):
            story.append(p("FICTIONAL EXAMPLE / FOR TEMPLATE PREVIEW ONLY", "label"))
        story.append(p(candidate["name"], "name"))
        if candidate.get("headline"):
            story.append(p(candidate["headline"], "headline"))
        contacts = []
        for contact in candidate["contact"]:
            if isinstance(contact, dict):
                label = escape(checked_text(contact["label"], "header-contact"))
                contacts.append(f"<link href={quoteattr(contact['url'])}><u>{label}</u></link>")
            else:
                contacts.append(escape(checked_text(contact, "header-contact")))
        story.append(Paragraph(" | ".join(contacts), styles["header-contact"]))
        return story

    def rule():
        return HRFlowable(
            width="100%",
            thickness=0.65,
            color=colors.HexColor(theme["accent"]),
            spaceAfter=2 if compact else 4,
        )

    def heading(text):
        divider = rule()
        divider.keepWithNext = True
        return [p(text, "section"), divider]

    def entry_heading(entry):
        title = escape(checked_text(entry["heading"], "entry"))
        if entry.get("heading_url"):
            title = f"<link href={quoteattr(entry['heading_url'])}><u>{title}</u></link>"
        detail = entry.get("detail")
        if detail:
            tail = escape(checked_text(detail, "body"))
            title += f"<font name={quoteattr(styles['body'].fontName)}>{tail}</font>"
        left = Paragraph(title, styles["entry"])
        if not entry.get("dates"):
            return left
        dates = checked_text(entry["dates"], "dates")
        available = (A4 if paper == "A4" else LETTER)[0] - 2 * theme["margin_pt"] - 12
        date_width = min(
            available * 0.42,
            pdfmetrics.stringWidth(dates, styles["dates"].fontName, styles["dates"].fontSize) + 2,
        )
        row = Table(
            [[left, p(dates, "dates")]],
            colWidths=[available - date_width, date_width],
            style=[
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (0, 0), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ],
        )
        row.spaceBefore = styles["entry"].spaceBefore
        row.spaceAfter = styles["entry"].spaceAfter
        return row

    documents = []
    if "resume" in data:
        summary_title = data["resume"].get("summary_title", "Profile")
        resume = header() + heading(summary_title.upper()) + [p(data["resume"]["summary"])]
        for section in data["resume"]["sections"]:
            for index, entry in enumerate(section["entries"]):
                block = heading(section["title"].upper()) if index == 0 else []
                block.append(entry_heading(entry))
                if entry.get("meta"):
                    block.append(p(entry["meta"], "meta"))
                if entry.get("text"):
                    block.append(p(entry["text"]))
                block.extend(p("- " + bullet, "bullet") for bullet in entry.get("bullets", []))
                if entry.get("links"):
                    links = []
                    for link in entry["links"]:
                        label = escape(checked_text(link["label"], "contact"))
                        links.append(f"<link href={quoteattr(link['url'])}><u>{label}</u></link>")
                    block.append(Paragraph(" | ".join(links), styles["contact"]))
                block[-1].keepWithNext = False
                resume.append(KeepTogether(block))
        documents.append(
            (
                "resume.pdf",
                resume,
                "Resume",
                [
                    checked_text(section["title"].upper(), "section")
                    for section in data["resume"]["sections"]
                ],
            )
        )
    if "letter" in data:
        letter = data["letter"]
        cover = header() + [rule(), Spacer(1, 6), p(letter["date"]), Spacer(1, 9)]
        cover += [p(line) for line in letter["recipient"]]
        cover += [
            Spacer(1, 10),
            p(letter["subject"], "entry"),
            Spacer(1, 12),
            p(letter["salutation"], "letter"),
        ]
        cover += [p(paragraph, "letter") for paragraph in letter["paragraphs"]]
        cover += [p(letter["closing"], "closing"), p(letter["signature"], "entry")]
        documents.append(
            (
                "cover-letter.pdf",
                cover,
                "Cover Letter",
                [
                    checked_text(letter["subject"], "entry"),
                    checked_text(letter["signature"], "entry"),
                ],
            )
        )

    report = {
        "format_version": 1,
        "template": "classic",
        "paper": paper,
        "layout": "compact" if compact else "standard",
        "fictional": data.get("fictional", False),
        "source_sha256": hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest(),
        "visual_review": "pending",
        "candidate_review": "pending",
        "documents": {},
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    # Publish the manifest last so readers can tell when the export is complete.
    with tempfile.TemporaryDirectory(dir=output_dir) as staging:
        stage = Path(staging)
        for filename, story, title, markers in documents:
            path = stage / filename
            SimpleDocTemplate(
                str(path),
                pagesize=A4 if paper == "A4" else LETTER,
                leftMargin=theme["margin_pt"],
                rightMargin=theme["margin_pt"],
                topMargin=theme["margin_pt"],
                bottomMargin=theme["margin_pt"],
                title=title,
                author="",
                pageCompression=1,
            ).build(story)
            reader = PdfReader(path)
            if one_page and filename == "resume.pdf" and len(reader.pages) != 1:
                if compact:
                    raise ValueError(
                        "CV does not fit on one page at 9.5 pt. Shorten less relevant content "
                        "or export without --one-page if the page limit is flexible."
                    )
                raise _PageLimitError
            extracted = "\n\n".join(page.extract_text() or "" for page in reader.pages)
            expected = [checked_text(candidate["name"], "name"), *markers]
            normalized = " ".join(extracted.split())
            missing_text = any(" ".join(value.split()) not in normalized for value in expected)
            unmapped_glyphs = shape and any(category(char) == "Co" for char in extracted)
            if missing_text or unmapped_glyphs:
                raise ValueError(
                    f"Could not verify selectable text in {filename}. Try another font or export from a document editor that supports the script."
                )
            path.with_suffix(".txt").write_text(extracted, encoding="utf-8")
            report["documents"][filename] = {
                "pages": len(reader.pages),
                "bytes": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "basic_text_check": "passed",
            }
        (stage / "manifest.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        created = []
        try:
            for name in names:
                if not (stage / name).is_file():
                    continue
                path = output_dir / name
                with path.open("xb") as destination:
                    created.append(path)
                    destination.write((stage / path.name).read_bytes())
        except OSError:
            for path in reversed(created):
                path.unlink(missing_ok=True)
            raise
    return report
