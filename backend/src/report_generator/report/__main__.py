"""Builds the report for a context and writes it as PDF: python -m report_generator.report --id=<context id> [--fresh]

Phases already in the saved state are skipped; --fresh runs all of them again.
"""

import argparse
import logging
from pathlib import Path

from report_generator import config
from report_generator.rendering.service import render
from report_generator.report import service

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s")
logging.getLogger("httpx2").setLevel(logging.WARNING)

parser = argparse.ArgumentParser(prog="python -m report_generator.report")
parser.add_argument("--id", required=True, help="the context id, as returned by POST /contexts")
parser.add_argument("--fresh", action="store_true", help="run all phases again instead of resuming")
arguments = parser.parse_args()

output = config.LOCAL_DATA_DIR / "report.pdf"
output.write_bytes(render(service.build(arguments.id, fresh=arguments.fresh)))
print(f"context {arguments.id}: {Path(output).resolve()}")
