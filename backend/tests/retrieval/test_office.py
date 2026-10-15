import io

import docx
import openpyxl
import pptx
import pymupdf
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.util import Inches

from report_generator.retrieval import service
from report_generator.retrieval.schemas import PageVisuals, Visual

PHOTO = Visual(kind="photo", title="", lines=["crack in concrete"])


def png(size=400):
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, size, size), False)
    pixmap.clear_with(90)
    return pixmap.tobytes("png")


def extract(path):
    (document,), jobs = service.read_files([path])
    service.describe_pages(jobs)
    return document


def fake_vision(monkeypatch):
    calls = []
    monkeypatch.setattr(
        service.llm, "complete", lambda messages, schema, model: calls.append(messages) or PageVisuals(visuals=[PHOTO])
    )
    return calls


def test_pptx_text_table_chart_and_large_pictures_only(tmp_path, monkeypatch):
    calls = fake_vision(monkeypatch)
    deck = pptx.Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[5])
    slide.shapes.title.text = "Break-even"
    table = slide.shapes.add_table(2, 2, Inches(0.5), Inches(1.5), Inches(4), Inches(1)).table
    table.cell(0, 0).text, table.cell(0, 1).text, table.cell(1, 0).text, table.cell(1, 1).text = (
        "Code",
        "Modell",
        "D",
        "Silicon",
    )
    chart_data = CategoryChartData()
    chart_data.categories = ["0", "75", "150"]
    chart_data.add_series("Serienlösung", (0, 1.43, 2.85))
    slide.shapes.add_chart(XL_CHART_TYPE.LINE, Inches(5), Inches(1.5), Inches(4), Inches(3), chart_data)
    slide.shapes.add_picture(io.BytesIO(png()), Inches(0.5), Inches(3), Inches(4), Inches(3))
    slide.shapes.add_picture(io.BytesIO(png(50)), Inches(9), Inches(7), Inches(0.3), Inches(0.3))
    path = tmp_path / "deck.pptx"
    deck.save(path)

    page = extract(path).pages[0]

    assert page.text == "Break-even\nCode | Modell\nD | Silicon"
    assert page.visuals[0].lines == ["Chart type: line", "- Serienlösung: 0 = 0.0, 75 = 1.43, 150 = 2.85"]
    assert page.visuals[1:] == [PHOTO]
    assert len(calls) == 2


def test_docx_text_tables_and_images(tmp_path, monkeypatch):
    fake_vision(monkeypatch)
    document = docx.Document()
    document.add_paragraph("The prototype reduced latency by 37 percent.")
    document.add_table(rows=1, cols=2).rows[0].cells[0].text = "Crack width"
    document.add_picture(io.BytesIO(png()))
    path = tmp_path / "paper.docx"
    document.save(path)

    page = extract(path).pages[0]

    assert page.text == "The prototype reduced latency by 37 percent.\nCrack width | "
    assert page.visuals == [PHOTO]


def test_xlsx_one_page_per_sheet(tmp_path):
    workbook = openpyxl.Workbook()
    workbook.active.append(["Target", "Error"])
    workbook.active.append([105, 1.99])
    workbook.create_sheet("Empty")
    path = tmp_path / "data.xlsx"
    workbook.save(path)

    pages = extract(path).pages

    assert pages[0].text == "Sheet: Sheet\nTarget\tError\n105\t1.99"
    assert pages[1].text == "Sheet: Empty\n"
