#!/usr/bin/env python3
"""Build the Word report from the editable Markdown source in docs/report/report.md."""
import argparse
import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt
from docx.enum.text import WD_COLOR_INDEX

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "report" / "report.md"
OUTPUT = ROOT / "docs" / "report" / "AIana_Report.docx"
IMAGE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
INLINE = re.compile(
    r"(\*\*.*?\*\*|\*.*?\*|AIana|\[TO FILL WITH REAL GLOVE DATA\]|\[PHOTO OF GLOVE\]|\[CIRCUIT DIAGRAM\])"
)


def _inline(paragraph, text):
    for part in INLINE.split(text):
        if not part:
            continue
        bold = part.startswith("**") and part.endswith("**")
        italic = not bold and part.startswith("*") and part.endswith("*")
        visible = part[2:-2] if bold else part[1:-1] if italic else part
        if visible == "AIana":
            ai = paragraph.add_run("AI")
            ai.font.name = "Georgia"
            ai.bold = True
            ai.italic = italic
            ana = paragraph.add_run("ana")
            ana.bold = bold
            ana.italic = italic
            continue
        run = paragraph.add_run(visible)
        run.bold = bold
        run.italic = italic
        if any(tag in visible for tag in (
            "[TO FILL WITH REAL GLOVE DATA]", "[PHOTO OF GLOVE]", "[CIRCUIT DIAGRAM]"
        )):
            run.bold = True
            run.font.highlight_color = WD_COLOR_INDEX.YELLOW


def _add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = paragraph.add_run("Page ")
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    run._r.addnext(field)


def _is_table_separator(line):
    cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells)


def _table_cells(line):
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _add_table(document, rows):
    width = max(len(row) for row in rows)
    table = document.add_table(rows=1, cols=width)
    table.style = "Light Shading Accent 1"
    for row_index, values in enumerate(rows):
        cells = table.rows[0].cells if row_index == 0 else table.add_row().cells
        for column, cell in enumerate(cells):
            cell.text = ""
            paragraph = cell.paragraphs[0]
            if column < len(values):
                _inline(paragraph, values[column])
            for run in paragraph.runs:
                run.font.size = Pt(11)
                if row_index == 0:
                    run.bold = True
    document.add_paragraph()


def _set_styles(document):
    normal = document.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    normal.paragraph_format.line_spacing = 1.15
    normal.paragraph_format.space_after = Pt(6)

    for name, size in (("Title", 24), ("Heading 1", 15), ("Heading 2", 12)):
        style = document.styles[name]
        style.font.name = "Calibri"
        style.font.size = Pt(size)
        style.font.bold = True
        if name != "Title":
            style.paragraph_format.keep_with_next = True

    caption = document.styles["Caption"]
    caption.font.name = "Calibri"
    caption.font.size = Pt(11)
    caption.font.italic = True


def build_report(source=SOURCE, output=OUTPUT):
    source = Path(source)
    output = Path(output)
    document = Document()
    _set_styles(document)
    section = document.sections[0]
    section.top_margin = Inches(0.75)
    section.bottom_margin = Inches(0.75)
    section.left_margin = Inches(0.85)
    section.right_margin = Inches(0.85)
    _add_page_number(section.footer.paragraphs[0])

    lines = source.read_text(encoding="utf-8").splitlines()
    on_cover = True
    in_references = False
    index = 0
    while index < len(lines):
        stripped = lines[index].strip()
        if not stripped:
            index += 1
            continue
        if stripped == "---":
            if on_cover:
                document.add_page_break()
                on_cover = False
            index += 1
            continue
        if stripped.startswith("# "):
            paragraph = document.add_paragraph(style="Title")
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            _inline(paragraph, stripped[2:].strip())
            index += 1
            continue
        if stripped.startswith("## "):
            paragraph = document.add_paragraph(stripped[3:].strip(), style="Heading 1")
            if stripped.startswith("## References"):
                paragraph.paragraph_format.page_break_before = True
                in_references = True
            index += 1
            continue
        if stripped.startswith("### "):
            document.add_paragraph(stripped[4:].strip(), style="Heading 2")
            index += 1
            continue
        if stripped.startswith("|"):
            table_rows = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                current = lines[index].strip()
                if not _is_table_separator(current):
                    table_rows.append(_table_cells(current))
                index += 1
            _add_table(document, table_rows)
            continue
        image_match = IMAGE.fullmatch(stripped)
        if image_match:
            image_path = (source.parent / image_match.group(2)).resolve()
            if not image_path.is_file():
                raise FileNotFoundError(f"Report image is missing: {image_path}")
            paragraph = document.add_paragraph()
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            from PIL import Image  # cap the height so tall photos fit on one page
            with Image.open(image_path) as picture:
                aspect = picture.width / picture.height
            width = Inches(min(6.3, 4.6 * aspect))
            paragraph.add_run().add_picture(str(image_path), width=width)
            index += 1
            continue
        if stripped.startswith("- "):
            paragraph = document.add_paragraph(style="List Bullet")
            _inline(paragraph, stripped[2:].strip())
            index += 1
            continue
        if re.match(r"\d+\.\s", stripped):
            paragraph = document.add_paragraph(style="List Number")
            _inline(paragraph, re.sub(r"^\d+\.\s+", "", stripped))
            index += 1
            continue

        paragraph_text = [stripped]
        index += 1
        while index < len(lines):
            candidate = lines[index].strip()
            if (
                not candidate
                or candidate == "---"
                or candidate.startswith(("#", "|", "- "))
                or IMAGE.fullmatch(candidate)
                or re.match(r"\d+\.\s", candidate)
            ):
                break
            paragraph_text.append(candidate)
            index += 1
        paragraph = document.add_paragraph(style="Caption" if stripped.startswith("**Figure ") or stripped.startswith("**Table ") else "Normal")
        if on_cover:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if in_references:
            paragraph.paragraph_format.left_indent = Inches(0.5)
            paragraph.paragraph_format.first_line_indent = Inches(-0.5)
        _inline(paragraph, " ".join(paragraph_text))

    document.core_properties.title = "AIana: Adaptive Gesture Glove"
    document.core_properties.subject = "AI2002 Artificial Intelligence, Fall 2026"
    document.core_properties.author = "Group 3"
    output.parent.mkdir(parents=True, exist_ok=True)
    document.save(output)
    print(f"Wrote {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--out", type=Path, default=OUTPUT)
    args = parser.parse_args()
    build_report(args.source, args.out)


if __name__ == "__main__":
    main()
