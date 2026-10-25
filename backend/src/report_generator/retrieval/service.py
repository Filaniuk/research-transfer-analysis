import base64
import logging
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pymupdf

from report_generator import config
from report_generator.llm import service as llm
from report_generator.llm import web
from report_generator.retrieval import office, pdf, prompts
from report_generator.retrieval.schemas import Document, Images, Page, PageVisuals, Visual

log = logging.getLogger(__name__)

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
    """Raw text of every page, plus the page images that still need describing."""
    documents, jobs = [], []
    for path in paths:
        document, images = read_file(path)
        documents.append(document)
        jobs += [(document.pages[index], image) for index, image in images]
    return documents, jobs


def read_url(url: str) -> Document:
    """A web page as one more document: its full text as page 1, named by its URL."""
    text = web.extract(url)
    return Document(name=url, pages=[Page(number=1, text=text)]) if text else Document(name=url, error="not readable")


def describe_pages(jobs: Jobs) -> None:
    with ThreadPoolExecutor(config.LLM_WORKERS) as pool:
        for (page, _), (visuals, error) in zip(jobs, pool.map(lambda job: describe(job[1], job[0].text), jobs)):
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


def describe(image: bytes, page_text: str) -> tuple[list[Visual], str | None]:
    try:
        with pymupdf.open(stream=image) as doc:
            url = "data:image/png;base64," + base64.b64encode(pdf.render(doc[0])).decode()
        prompt = prompts.VISION_PROMPT.format(text=page_text.strip()[:4000] or "(none)")
        draft = ask_vision(prompt, url)
        if not draft.visuals:
            return [], None
        verify = prompts.VERIFY_PROMPT.format(draft=draft.model_dump_json(indent=1))
        return ask_vision(f"{prompt}\n\n{verify}", url).visuals, None
    except Exception as error:
        log.exception("vision failed")
        return [], str(error)


def ask_vision(prompt: str, image_url: str) -> PageVisuals:
    content = [{"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": image_url}}]
    return llm.complete([{"role": "user", "content": content}], PageVisuals, model=config.VISION_MODEL)
