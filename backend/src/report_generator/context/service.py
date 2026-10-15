import shutil
import uuid
import zipfile
from pathlib import Path

from fastapi import UploadFile

from report_generator import config
from report_generator.context.schemas import Context


def archive_context(title: str, files: list[UploadFile]) -> Context:
    context_id = uuid.uuid4().hex
    folder = config.LOCAL_DATA_DIR / "contexts"
    folder.mkdir(parents=True, exist_ok=True)

    names = []
    with zipfile.ZipFile(folder / f"{context_id}.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for i, upload in enumerate(files):
            # untrusted filename: drop any path, index avoids collisions
            name = f"{i}_{Path(upload.filename or 'file').name}"
            with archive.open(name, "w") as out:
                shutil.copyfileobj(upload.file, out)
            names.append(name)

    return Context(id=context_id, title=title, files=names)
