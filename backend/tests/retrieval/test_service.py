import zipfile

import pymupdf

from report_generator.retrieval import service
from report_generator.retrieval.schemas import PageVisuals, Visual

CHART = Visual(kind="chart", title="Break-even", lines=["| Systeme | Kosten |", "| 75.000 | 1,43 |"])


def pdf_with_text_page_and_image_page():
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "Plain text page")
    image_page = doc.new_page()
    image_page.insert_text((72, 72), "Figure page")
    picture = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 200, 200), False)
    picture.clear_with(120)
    image_page.insert_image(pymupdf.Rect(72, 100, 372, 400), pixmap=picture)
    return doc.tobytes()


def test_extract_context_describes_only_visual_pages(tmp_path, monkeypatch):
    prompts = []
    monkeypatch.setattr(
        service.llm,
        "complete",
        lambda messages, schema, model: prompts.append(messages) or PageVisuals(visuals=[CHART, CHART]),
    )
    archive = tmp_path / "context.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("0_paper.pdf", pdf_with_text_page_and_image_page())
        zf.writestr("1_notes.md", "# Notes")
        zf.writestr("2_data.bin", b"\x00")
        zf.writestr("__MACOSX/._0_paper.pdf", b"\x00")
        zf.writestr("folder/.DS_Store", b"\x00")

    paper, notes, unknown = service.extract_context(archive)

    assert [page.visuals for page in paper.pages] == [[], [CHART]]
    assert "Plain text page" in paper.pages[0].text
    text, image = prompts[0][0]["content"]
    assert "Figure page" in text["text"]
    assert image["image_url"]["url"].startswith("data:image/png;base64,")
    verify_text, verify_image = prompts[1][0]["content"]
    assert "Draft:" in verify_text["text"]
    assert "75.000" in verify_text["text"]
    assert verify_image == image
    assert len(prompts) == 2
    assert notes.pages[0].text == "# Notes"
    assert unknown.error == "unsupported file type: .bin"


def test_vision_failure_keeps_page_text(tmp_path, monkeypatch):
    def fail(messages, schema, model):
        raise RuntimeError("gateway down")

    monkeypatch.setattr(service.llm, "complete", fail)
    path = tmp_path / "paper.pdf"
    path.write_bytes(pdf_with_text_page_and_image_page())

    page = service.extract_files([path])[0].pages[1]

    assert "Figure page" in page.text
    assert page.vision_error == "gateway down"
