import base64
import logging
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pymupdf

from report_generator import config
from report_generator.llm import service as llm
from report_generator.retrieval import office, pdf
from report_generator.retrieval.schemas import Document, Images, Page, PageVisuals, Visual

log = logging.getLogger(__name__)

TEXT_SUFFIXES = {".txt", ".md", ".csv", ".json", ".html", ".htm", ".xml"}
PYMUPDF_SUFFIXES = {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp", ".svg", ".xps", ".epub"}
EXTRACTORS = {
    **dict.fromkeys(TEXT_SUFFIXES, lambda path: ([Page(number=1, text=path.read_text(errors="replace"))], [])),
    **dict.fromkeys(PYMUPDF_SUFFIXES, pdf.pdf_pages),
    ".pptx": office.pptx_pages,
    ".docx": office.docx_pages,
    ".xlsx": office.xlsx_pages,
}

VISION_PROMPT = """You are a precise document transcriber for a research pipeline. Later steps never see the image;
they rely only on your output.

Task: find every visual on the page (chart, diagram, table, matrix, map, photo, screenshot, infographic or any other
graphic) and transcribe each one as Markdown that carries the same information as the visual. The test: a reader who
never saw the image can redraw it and answer every question the visual answers. Return the Markdown of a visual as
its list of lines: one item per table row, value row, connection, group or statement.

Transcribe by the kind of information, not by the kind of visual, and combine as needed:
- Grid of cells (tables, matrices, checklists): a Markdown table with every row and column; marks such as dots,
  ticks or colours go into their cells.
- Quantities (charts, gauges, scales): a Markdown table of the underlying values, every category or x value with each
  series' value, read off the axes; mark estimated values with ≈.
- Relations (flows, networks, hierarchies): one line per connection, "A -> B: label", where B is the element the
  arrowhead touches; check each arrowhead before writing the line. Also list elements without connections.
- Grouping (boxes, columns, regions, colour coding): "Group: member, member"; state what each colour or symbol means.
- Order and position (steps, levels, timelines, quadrants, maps): the order, and the region each item sits in;
  describe regions as they are drawn, never force them into a grid.
- Pictures (photos, screenshots, illustrations): what is shown and where, and every label or annotation.

Rules:
- Exhaustive: never sample or shorten; "...", "etc." and "and more" are not allowed.
- Exact: keep text verbatim in its original language, numbers with their units.
- Only what is visible: no interpretation, conclusions, counts or totals of your own. Write "illegible" when
  something cannot be read.
- Never describe colours, fonts, shapes, borders or layout for their own sake. Only when styling encodes information
  (a legend colour, a highlighted cell or column), state that information, e.g. "highlighted: column X".
- One entry per visual; its parts belong inside it, including its legend, notes, footnotes, caption and source
  line. The document template (page headers, footers, dates, page numbers, recurring logos) is never a visual nor
  part of one; running text is extracted separately.
- A page without visuals returns an empty list."""

VERIFY_PROMPT = """Below is a draft transcription of this page made with the instructions above. It may contain errors.
Check it against the image item by item and return the corrected transcription in the same format:
- Connections: look at where each arrowhead is drawn and fix the direction where the draft is wrong.
- Regions and groups: check how far each region extends and which items it contains, exactly as drawn.
- Values, labels and cells: compare each one with the image; fix misreadings, add what is missing, remove what is
  not in the image.
Keep everything that is already correct unchanged.

Draft:"""


def extract_context(archive_path: Path) -> list[Document]:
    with zipfile.ZipFile(archive_path) as archive, tempfile.TemporaryDirectory() as folder:
        paths = []
        for name in archive.namelist():
            # ! Implement a better logic for skipping system runtime files.
            if name.endswith("/") or any(part.startswith((".", "__MACOSX")) for part in Path(name).parts):
                continue
            path = Path(folder) / Path(name).name
            path.write_bytes(archive.read(name))
            paths.append(path)
        return extract_files(paths)


def extract_files(paths: list[Path]) -> list[Document]:
    documents, jobs = [], []
    for path in paths:
        document, images = read_file(path)
        documents.append(document)
        jobs += [(document.pages[index], image) for index, image in images]
    with ThreadPoolExecutor(config.VISION_WORKERS) as pool:
        for (page, _), (visuals, error) in zip(jobs, pool.map(lambda job: describe(job[1], job[0].text), jobs)):
            for visual in visuals:
                if visual not in page.visuals:
                    page.visuals.append(visual)
            page.vision_error = error or page.vision_error
    return documents


def read_file(path: Path) -> tuple[Document, Images]:
    extractor = EXTRACTORS.get(path.suffix.lower())
    if not extractor:
        return Document(name=path.name, error=f"unsupported file type: {path.suffix.lower() or 'none'}"), []
    try:
        pages, images = extractor(path)
        return Document(name=path.name, pages=pages), images
    except Exception as error:
        log.exception("extraction failed for %s", path.name)
        return Document(name=path.name, error=str(error)), []


def describe(image: bytes, page_text: str) -> tuple[list[Visual], str | None]:
    try:
        with pymupdf.open(stream=image) as doc:
            url = "data:image/png;base64," + base64.b64encode(pdf.render(doc[0])).decode()
        prompt = f"{VISION_PROMPT}\n\nText layer of this page:\n{page_text.strip()[:4000] or '(none)'}"
        draft = ask_vision(prompt, url)
        if not draft.visuals:
            return [], None
        return ask_vision(f"{prompt}\n\n{VERIFY_PROMPT}\n{draft.model_dump_json(indent=1)}", url).visuals, None
    except Exception as error:
        log.exception("vision failed")
        return [], str(error)


def ask_vision(prompt: str, image_url: str) -> PageVisuals:
    content = [{"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": image_url}}]
    return llm.complete([{"role": "user", "content": content}], PageVisuals, model=config.VISION_MODEL)
