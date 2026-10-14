import contextlib
from pathlib import Path

import docx
import openpyxl
import pptx
from docx.table import Table
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.shapes.picture import Picture

from report_generator.retrieval.schemas import Images, Page, Visual

MIN_SHARE = 0.05


def pptx_pages(path: Path) -> tuple[list[Page], Images]:
    deck = pptx.Presentation(str(path))
    slide_area = deck.slide_width * deck.slide_height
    pages, images = [], []
    for index, slide in enumerate(deck.slides):
        lines, visuals = [], []
        for shape in walk(slide.shapes):
            if shape.has_text_frame and shape.text_frame.text.strip():
                lines.append(shape.text_frame.text)
            if shape.has_table:
                lines += [" | ".join(cell.text for cell in row.cells) for row in shape.table.rows]
            if shape.has_chart:
                visuals.append(chart_visual(shape.chart))
            if isinstance(shape, Picture) and (shape.width or 0) * (shape.height or 0) >= MIN_SHARE * slide_area:
                with contextlib.suppress(ValueError):  # linked, not embedded
                    images.append((index, shape.image.blob))
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame.text.strip():
            lines.append(f"Speaker notes: {slide.notes_slide.notes_text_frame.text}")
        pages.append(Page(number=index + 1, text="\n".join(lines), visuals=visuals))
    return pages, images


def walk(shapes):
    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from walk(shape.shapes)
        else:
            yield shape


def chart_visual(chart) -> Visual:
    title = chart.chart_title.text_frame.text if chart.has_title and chart.chart_title.has_text_frame else ""
    lines = [f"Chart type: {chart.chart_type.name.lower()}"]
    for plot in chart.plots:
        categories = list(plot.categories)
        for series in plot.series:
            values = zip(categories, series.values) if categories else enumerate(series.values, 1)
            lines.append(f"- {series.name}: " + ", ".join(f"{label} = {value}" for label, value in values))
    return Visual(kind="chart", title=title, lines=lines)


def docx_pages(path: Path) -> tuple[list[Page], Images]:
    document = docx.Document(str(path))
    lines = []
    for block in document.iter_inner_content():
        if isinstance(block, Table):
            lines += [" | ".join(cell.text for cell in row.cells) for row in block.rows]
        elif block.text.strip():
            lines.append(block.text)
    images = [
        (0, rel.target_part.blob)
        for rel in document.part.rels.values()
        if rel.reltype.endswith("/image") and not rel.is_external
    ]
    return [Page(number=1, text="\n".join(lines))], images


def xlsx_pages(path: Path) -> tuple[list[Page], Images]:
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    pages = []
    for index, sheet in enumerate(workbook.worksheets, 1):
        rows = (
            "\t".join("" if value is None else str(value) for value in row) for row in sheet.iter_rows(values_only=True)
        )
        pages.append(Page(number=index, text=f"Sheet: {sheet.title}\n" + "\n".join(row for row in rows if row.strip())))
    workbook.close()
    return pages, []
