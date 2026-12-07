import base64
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pymupdf

from report_generator import config
from report_generator.llm import service as llm
from report_generator.llm import web
from report_generator.retrieval import office, pdf, prompts
from report_generator.retrieval.schemas import Document, Images, Page, PageVisuals, Visual

log = logging.getLogger(__name__)

VISION_BATCH = 40
VISION_PAUSE = 30

EXTRACTORS = {
    **dict.fromkeys(
        (".txt", ".md", ".csv", ".json", ".html", ".htm", ".xml"),
        lambda path: ([Page(number=1, text=path.read_text(errors="replace"))], []),
    ),
    **dict.fromkeys(
        (".pdf", ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp", ".svg", ".xps", ".epub"),
        pdf.pdf_pages,
    ),
    ".pptx": office.pptx_pages,
    ".docx": office.docx_pages,
    ".xlsx": office.xlsx_pages,
}


type Jobs = list[tuple[Page, bytes]]


def read_files(paths: list[Path]) -> tuple[list[Document], Jobs]:
    """Reads the text of every page and the page images to describe."""
    documents, jobs = [], []
    for path in paths:
        document, images = read_file(path)
        documents.append(document)
        jobs += [(document.pages[index], image) for index, image in images]
    return documents, jobs


def read_url(url: str) -> Document:
    """Reads a web page as one more document."""
    text = web.extract(url)
    return Document(name=url, pages=[Page(number=1, text=text)]) if text else Document(name=url, error="not readable")


def describe_pages(jobs: Jobs) -> None:
    """Describes the page images, half with each vision model."""
    half = (len(jobs) + 1) // 2
    parts = [(jobs[:half], config.VISION_MODEL), (jobs[half:], config.SECOND_VISION_MODEL)]
    with ThreadPoolExecutor(len(parts)) as pool:
        list(pool.map(lambda part: describe_part(*part), parts))


def describe_part(jobs: Jobs, model: str) -> None:
    """Describes the page images with one model, in batches with pauses."""
    for start in range(0, len(jobs), VISION_BATCH):
        if start:
            log.info("vision: %s described %d of %d images, pausing %d s", model, start, len(jobs), VISION_PAUSE)
            time.sleep(VISION_PAUSE)
        batch = jobs[start : start + VISION_BATCH]
        with ThreadPoolExecutor(config.LLM_WORKERS) as pool:
            described = pool.map(lambda job: describe(job[1], job[0].text, model), batch)
            for (page, _), (visuals, error) in zip(batch, described):
                for visual in visuals:
                    if visual not in page.visuals:
                        page.visuals.append(visual)
                page.vision_error = error or page.vision_error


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


def describe(image: bytes, page_text: str, model: str) -> tuple[list[Visual], str | None]:
    try:
        with pymupdf.open(stream=image) as doc:
            url = "data:image/png;base64," + base64.b64encode(pdf.render(doc[0])).decode()
        prompt = prompts.VISION_PROMPT.format(text=page_text.strip()[:4000] or "(none)")
        draft = ask_vision(prompt, url, model)
        if not draft.visuals:
            return [], None
        verify = prompts.VERIFY_PROMPT.format(draft=draft.model_dump_json(indent=1))
        return ask_vision(f"{prompt}\n\n{verify}", url, model).visuals, None
    except Exception as error:
        log.exception("vision failed")
        return [], str(error)


def ask_vision(prompt: str, image_url: str, model: str) -> PageVisuals:
    """Transcribes the visuals of one page image."""
    content = [{"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": image_url}}]
    return llm.complete([{"role": "user", "content": content}], PageVisuals, model=model, thinking=False)
