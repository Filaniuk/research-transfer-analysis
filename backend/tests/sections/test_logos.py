import pymupdf
import pytest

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
        "https://cdn.example/logo.svg",
        "https://acme.example/apple-touch-icon.png",
    ]
    svg = logos.logo("https://acme.example/products/twin")
    assert 'width="128" height="128"' in svg
    assert "data:image/png;base64," in svg


def test_logo_is_empty_when_the_homepage_cannot_be_read(monkeypatch):
    def fetched(url):
        raise OSError("connection refused")

    monkeypatch.setattr(logos.web, "fetched", fetched)

    assert logos.logo("https://acme.example/") == ""
