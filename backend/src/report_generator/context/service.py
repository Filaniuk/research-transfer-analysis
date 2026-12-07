import json
import logging
import shutil
import uuid
from pathlib import Path

from fastapi import UploadFile

from report_generator import config, db
from report_generator.context.schemas import Context
from report_generator.retrieval import service as retrieval
from report_generator.retrieval.schemas import Document

log = logging.getLogger(__name__)


def folder(context_id: str) -> Path:
    return config.LOCAL_DATA_DIR / "contexts" / context_id


def save_context(title: str, project_url: str | None, context_urls: list[str], files: list[UploadFile]) -> Context:
    context = Context(id=uuid.uuid4().hex, title=title, project_url=project_url, context_urls=context_urls, files=[])
    folder(context.id).mkdir(parents=True)
    for i, upload in enumerate(files):
        # untrusted filename: drop any path, index avoids collisions
        name = f"{i}_{Path(upload.filename or 'file').name}"
        with open(folder(context.id) / name, "wb") as out:
            shutil.copyfileobj(upload.file, out)
        context.files.append(name)
    with db.transaction() as connection:
        connection.execute(
            "INSERT INTO contexts (id, title, project_url, context_urls, files, status) VALUES (?, ?, ?, ?, ?, ?)",
            (
                context.id,
                context.title,
                context.project_url,
                json.dumps(context.context_urls),
                json.dumps(context.files),
                context.status,
            ),
        )
    return context


def process_context(context_id: str) -> None:
    try:
        context = get_context(context_id)
        documents, jobs = retrieval.read_files([folder(context_id) / name for name in context.files])
        pages = web_documents(context)
        documents += pages
        context.project_page = project_page(context, pages)
        texts = [
            document.model_dump(exclude={"pages": {"__all__": {"visuals", "vision_error"}}}) for document in documents
        ]
        update(context_id, user_text_json=json.dumps(texts, ensure_ascii=False))

        retrieval.describe_pages(jobs)
        visuals = [
            {"document": document.name, **page.model_dump(exclude={"text"})}
            for document in documents
            for page in document.pages
            if page.visuals or page.vision_error
        ]
        update(context_id, user_visuals_json=json.dumps(visuals, ensure_ascii=False))

        context.documents = documents
        update(
            context_id,
            user_context_json=context.model_dump_json(exclude={"status", "error"}),
            project_page=context.project_page,
            status="done",
        )
        log.info("processing done for context %s", context_id)
    except Exception as error:
        log.exception("processing failed for context %s", context_id)
        update(context_id, status="failed", error=str(error))
    finally:
        shutil.rmtree(folder(context_id), ignore_errors=True)


def web_documents(context: Context) -> list[Document]:
    """Reads the project page and the context URLs as documents."""
    return [
        retrieval.read_url(url) for url in dict.fromkeys(filter(None, [context.project_url, *context.context_urls]))
    ]


def project_page(context: Context, documents: list[Document]) -> str | None:
    """The project page's text, or None if it was not read."""
    page = next((it for it in documents if it.name == context.project_url and it.pages), None)
    return "\n".join(it.text for it in page.pages) if page else None


def read_pages(context: Context) -> None:
    """Reads the project page and the context URLs again and stores them."""
    pages = web_documents(context)
    names = {it.name for it in pages}
    context.documents = [it for it in context.documents or [] if it.name not in names] + pages
    context.project_page = project_page(context, pages)
    update(
        context.id,
        user_context_json=context.model_dump_json(exclude={"status", "error"}),
        project_page=context.project_page,
    )


def get_context(context_id: str) -> Context | None:
    with db.transaction() as connection:
        row = connection.execute("SELECT * FROM contexts WHERE id = ?", (context_id,)).fetchone()
    if row is None:
        return None
    if row["user_context_json"]:
        context = Context.model_validate_json(row["user_context_json"])
    else:
        context = Context(id=row["id"], title=row["title"], files=json.loads(row["files"]))
    context.project_url, context.context_urls = row["project_url"], json.loads(row["context_urls"] or "[]")
    context.project_page = row["project_page"]
    context.status, context.error = row["status"], row["error"]
    return context


def update(context_id: str, **columns: str | None) -> None:
    assignments = ", ".join(f"{column} = ?" for column in columns)
    with db.transaction() as connection:
        connection.execute(f"UPDATE contexts SET {assignments} WHERE id = ?", (*columns.values(), context_id))
