from pathlib import Path

import pymupdf

from report_generator.retrieval.schemas import Images, Page

RENDER_LONG_SIDE = 1600


def pdf_pages(path: Path) -> tuple[list[Page], Images]:
    with pymupdf.open(path) as doc:
        pages = [Page(number=page.number + 1, text=page.get_text()) for page in doc]
        return pages, [(page.number, render(page)) for page in doc if has_visuals(page)]


def has_visuals(page: pymupdf.Page) -> bool:
    covered = sum(abs(pymupdf.Rect(info["bbox"]) & page.rect) for info in page.get_image_info())
    return covered / abs(page.rect) >= 0.05 or len(page.get_drawings()) >= 4


def render(page: pymupdf.Page) -> bytes:
    zoom = RENDER_LONG_SIDE / max(page.rect.width, page.rect.height)
    return page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom)).tobytes("png")
