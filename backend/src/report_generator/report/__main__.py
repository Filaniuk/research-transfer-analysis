"""Builds the report for a context and writes it as PDF: python -m report_generator.report [context_id] [--fresh]

Phases already in the saved state are skipped; --fresh runs all of them again.
"""

import logging
import sys
from pathlib import Path

from report_generator import config, db
from report_generator.rendering.service import render
from report_generator.report import service

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s")
logging.getLogger("httpx2").setLevel(logging.WARNING)

fresh = "--fresh" in sys.argv
arguments = [argument for argument in sys.argv[1:] if argument != "--fresh"]
if arguments:
    context_id = arguments[0]
else:
    with db.transaction() as connection:
        query = "SELECT id FROM contexts WHERE user_context_json IS NOT NULL ORDER BY created_at DESC"
        row = connection.execute(query).fetchone()
    if row is None:
        sys.exit("no processed context yet: upload files via POST /contexts first")
    context_id = row["id"]

output = config.LOCAL_DATA_DIR / "report.pdf"
output.write_bytes(render(service.build(context_id, fresh=fresh)))
print(f"context {context_id}: {Path(output).resolve()}")
