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


def test_text_first_then_only_visual_pages_are_described_and_verified(tmp_path, monkeypatch):
    prompts = []
    monkeypatch.setattr(
        service.llm,
        "complete",
        lambda messages, schema, model: prompts.append(messages) or PageVisuals(visuals=[CHART, CHART]),
    )
    (tmp_path / "0_paper.pdf").write_bytes(pdf_with_text_page_and_image_page())
    (tmp_path / "1_notes.md").write_text("# Notes")
    (tmp_path / "2_data.bin").write_bytes(b"\x00")

    (paper, notes, unknown), jobs = service.read_files(sorted(tmp_path.iterdir()))

    assert "Plain text page" in paper.pages[0].text
    assert "Figure page" in paper.pages[1].text
    assert notes.pages[0].text == "# Notes"
    assert unknown.error == "unsupported file type: .bin"
    assert [page.number for page, _ in jobs] == [2]
    assert prompts == []

    service.describe_pages(jobs)

    assert [page.visuals for page in paper.pages] == [[], [CHART]]
    text, image = prompts[0][0]["content"]
    assert "Figure page" in text["text"]
    assert image["image_url"]["url"].startswith("data:image/png;base64,")
    verify_text, verify_image = prompts[1][0]["content"]
    assert "Draft:" in verify_text["text"]
    assert "75.000" in verify_text["text"]
    assert verify_image == image
    assert len(prompts) == 2


def test_vision_failure_keeps_page_text(tmp_path, monkeypatch):
    def fail(messages, schema, model):
        raise RuntimeError("gateway down")

    monkeypatch.setattr(service.llm, "complete", fail)
    path = tmp_path / "paper.pdf"
    path.write_bytes(pdf_with_text_page_and_image_page())

    (paper,), jobs = service.read_files([path])
    service.describe_pages(jobs)

    assert "Figure page" in paper.pages[1].text
    assert paper.pages[1].vision_error == "gateway down"
