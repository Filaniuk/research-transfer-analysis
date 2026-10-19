import pymupdf

from report_generator.rendering.service import render


def test_render_sets_json_content_as_plain_text_in_the_template():
    report = {
        "title": "RISC-V",
        "footer": "Forschungsradar 02/2026",
        "sections": [{"title": "Project overview", "subtitle": "Die Projekte", "paragraphs": ["Kosten #x und $y$"]}],
    }

    with pymupdf.open(stream=render(report)) as pdf:
        text = pdf[0].get_text()
        fonts = {font[3].split("+")[-1] for font in pdf[0].get_fonts()}

    assert "PROJECT OVERVIEW" in text
    assert "Kosten #x und $y$" in text
    assert {"Carlito-Bold", "LiberationSerif"} <= fonts
