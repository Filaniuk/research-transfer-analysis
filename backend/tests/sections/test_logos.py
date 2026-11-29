import io

import pymupdf
import pytest
from PIL import Image

from report_generator.sections import logos


def png(pixels):
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, pixels, pixels), False)
    pixmap.set_rect(pixmap.irect, (40, 120, 200))
    return pixmap.tobytes("png")


def test_logo_prefers_the_app_icon_skips_unreadable_and_tiny_ones_and_scales_it_down(monkeypatch):
    page = """<link rel="icon" href="/favicon.ico"><link rel="icon" type="image/png" sizes="32x32" href="/f32.png">
    <link rel='apple-touch-icon' href='/touch.png'><link rel="icon" sizes="192x192" href="/f192.png">
    <img class="site-logo" src="https://cdn.example/logo.svg"><img src="/team.jpg">"""
    files = {"https://acme.example/": page.encode(), "https://acme.example/touch.png": png(16)}
    files["https://acme.example/f192.png"] = png(192)
    monkeypatch.setattr(logos.web, "fetched", lambda url: files[url] if url in files else pytest.fail(f"read {url}"))

    assert logos.candidates(page, "https://acme.example/") == [
        "https://acme.example/touch.png",
        "https://acme.example/f192.png",
        "https://acme.example/f32.png",
        "https://acme.example/favicon.ico",
        "https://cdn.example/logo.svg",
        "https://acme.example/apple-touch-icon.png",
    ]
    svg = logos.logo("https://acme.example/products/twin")
    assert 'width="128" height="128"' in svg
    assert "data:image/png;base64," in svg


def test_an_image_is_a_logo_candidate_by_its_name_class_or_id_never_by_its_alt_text_or_as_a_photo():
    page = """<img src="/groepsfoto.jpg" alt="Groepsfoto partners met bord met logo's">
    <img class="header" id="brand-logo" src="/brand.png"><img src="/media/logo-team.jpg?w=576">
    <img src="/assets/logo.webp" alt="Startseite">"""

    assert logos.candidates(page, "https://port.example/") == [
        "https://port.example/brand.png",
        "https://port.example/assets/logo.webp",
        "https://port.example/apple-touch-icon.png",
        "https://port.example/favicon.ico",
    ]


def test_a_white_or_inverted_logo_is_no_candidate_since_it_vanishes_on_the_white_page():
    page = """<link rel="icon" href="/logo_white.svg"><img class="logo" src="/files/Logo-IPC_branco.png">
    <img id="logo" src="/assets/logo-negativ.png"><img class="logo" src="/assets/logo-color.png">"""

    assert logos.candidates(page, "https://firma.example/") == [
        "https://firma.example/assets/logo-color.png",
        "https://firma.example/apple-touch-icon.png",
        "https://firma.example/favicon.ico",
    ]


def ico(*pixels):
    out = io.BytesIO()
    Image.new("RGBA", (max(pixels), max(pixels)), (200, 30, 40, 255)).save(
        out, "ICO", sizes=[(it, it) for it in pixels]
    )
    return out.getvalue()


def test_an_ico_icon_is_read_at_its_largest_size_and_one_too_small_is_not():
    assert pymupdf.Pixmap(logos.normalized(ico(16, 32, 48))).width == 48
    assert logos.normalized(ico(16)) is None


def test_a_site_that_refuses_its_homepage_still_gets_its_icon_from_the_usual_address(monkeypatch):
    def fetched(url):
        if url == "https://bahn.example/favicon.ico":
            return ico(16, 48)
        raise OSError("HTTP Error 403: Forbidden")

    monkeypatch.setattr(logos.web, "fetched", fetched)

    assert "data:image/png;base64," in logos.logo("https://bahn.example/netz")


def test_logo_is_empty_when_the_homepage_cannot_be_read(monkeypatch):
    def fetched(url):
        raise OSError("connection refused")

    monkeypatch.setattr(logos.web, "fetched", fetched)

    assert logos.logo("https://acme.example/") == ""
