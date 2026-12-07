import base64
import io
import logging
import re
from urllib.parse import urljoin

import pymupdf
from PIL import Image

from report_generator.llm import web

log = logging.getLogger(__name__)

PIXELS = 128
MIN_PIXELS = 32
MAX_CANDIDATES = 6
TAG = re.compile(r"<(?:link|img)\b[^>]*>", re.IGNORECASE)
ATTRIBUTE = re.compile(r"""([\w:-]+)\s*=\s*["']([^"']*)["']""")
PHOTO = re.compile(r"\.jpe?g$", re.IGNORECASE)
ICO = b"\x00\x00\x01\x00"
LIGHT = re.compile(r"white|weiss|weiß|branco|blanco|blanc|negativ|invert", re.IGNORECASE)


def logo(url: str) -> str:
    """The site's icon as a small SVG; empty if none is found."""
    home = web.home(url)
    try:
        page = web.fetched(home).decode("utf-8", "replace")
    except (OSError, ValueError) as error:
        log.info("logo: could not read %s, trying the usual icon addresses: %s", home, error)
        page = ""
    for candidate in candidates(page, home):
        try:
            png = normalized(web.fetched(candidate))
        except (OSError, ValueError) as error:
            log.info("logo: could not read %s: %s", candidate, error)
            continue
        if png:
            log.info("logo: %s for %s", candidate, home)
            return wrapped(png)
    log.info("logo: none found on %s", home)
    return ""


def candidates(page: str, home: str) -> list[str]:
    """Icon addresses, best first."""
    tags = [dict((key.lower(), value) for key, value in ATTRIBUTE.findall(tag)) for tag in TAG.findall(page)]
    touch = [it["href"] for it in tags if "apple-touch-icon" in it.get("rel", "").lower() and it.get("href")]
    icons = [it for it in tags if "icon" in it.get("rel", "").lower().split() and it.get("href")]
    icons.sort(key=lambda it: (not it["href"].lower().endswith(".svg"), -width(it.get("sizes", ""))))
    images = [
        it["src"]
        for it in tags
        if it.get("src")
        and "logo" in " ".join(it.get(key, "") for key in ("src", "class", "id")).lower()
        and not PHOTO.search(it["src"].split("?")[0])
    ]
    found = [*touch, *(it["href"] for it in icons), *images, "/apple-touch-icon.png", "/favicon.ico"]
    addresses = (urljoin(home, href) for href in found)
    addresses = (it for it in addresses if not LIGHT.search(it.split("?")[0].rsplit("/", 1)[-1]))
    return [it for it in dict.fromkeys(addresses) if it.startswith(("http://", "https://"))][:MAX_CANDIDATES]


def width(sizes: str) -> int:
    return max((int(pixels) for pixels in re.findall(r"(\d+)x\d+", sizes)), default=0)


def normalized(data: bytes) -> bytes | None:
    """The image as a small PNG; None if it is unusable."""
    try:
        if data.startswith(ICO):
            data = largest(data)
        if b"<svg" in data[:2000]:
            with pymupdf.open(stream=data, filetype="svg") as document:
                zoom = PIXELS / max(document[0].rect.width, document[0].rect.height)
                pixmap = document[0].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=True)
        else:
            pixmap = pymupdf.Pixmap(data)
    except Exception as error:
        log.info("logo: not a readable image: %s", error)
        return None
    if min(pixmap.width, pixmap.height) < MIN_PIXELS:
        return None
    if pixmap.colorspace and pixmap.colorspace.n > 3:
        pixmap = pymupdf.Pixmap(pymupdf.csRGB, pixmap)
    if max(pixmap.width, pixmap.height) > PIXELS:
        zoom = PIXELS / max(pixmap.width, pixmap.height)
        pixmap = pymupdf.Pixmap(pixmap, round(pixmap.width * zoom), round(pixmap.height * zoom), None)
    return pixmap.tobytes("png")


def largest(ico: bytes) -> bytes:
    """Largest .ico image as PNG."""
    with Image.open(io.BytesIO(ico)) as image:
        image.size = max(image.info.get("sizes", {image.size}))
        out = io.BytesIO()
        image.save(out, "PNG")
    return out.getvalue()


def wrapped(png: bytes) -> str:
    """Wraps the PNG in an SVG for Typst."""
    pixmap = pymupdf.Pixmap(png)
    size = f'width="{pixmap.width}" height="{pixmap.height}"'
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" {size} '
        f'viewBox="0 0 {pixmap.width} {pixmap.height}"><image {size} '
        f'xlink:href="data:image/png;base64,{base64.b64encode(png).decode()}"/></svg>'
    )
