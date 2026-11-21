"""Builds the report for a context and writes it as PDF:
python -m report_generator.report --id=<context id> [--fresh] [--phase=<number> [--rerun-last-phase]]

Phases already in the saved state are skipped; --fresh runs all of them again; --phase stops after that phase and writes
the PDF with what the report has so far; --rerun-last-phase builds that phase again, keeping the earlier ones.
"""

import argparse
import logging
from pathlib import Path

from report_generator import config
from report_generator.rendering.service import render
from report_generator.report import service
from report_generator.sections import engine

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s")
logging.getLogger("httpx2").setLevel(logging.WARNING)
logging.getLogger("report_generator").setLevel(config.LOG_LEVEL)

phases = ", ".join(f"{number} {name}" for number, name in enumerate(engine.SECTIONS))
parser = argparse.ArgumentParser(prog="python -m report_generator.report")
parser.add_argument("--id", required=True, help="the context id, as returned by POST /contexts")
parser.add_argument("--fresh", action="store_true", help="run all phases again instead of resuming")
parser.add_argument(
    "--phase",
    type=int,
    choices=range(len(engine.SECTIONS)),
    help=f"stop after this phase and write the PDF with what exists ({phases})",
)
parser.add_argument(
    "--rerun-last-phase",
    action="store_true",
    help="with --phase: build that phase again and drop the later ones, keeping the earlier ones",
)
arguments = parser.parse_args()
if arguments.rerun_last_phase and arguments.phase is None:
    parser.error("--rerun-last-phase needs --phase")

report = service.build(arguments.id, fresh=arguments.fresh, phase=arguments.phase, rerun=arguments.rerun_last_phase)
if report.overview is None:
    print(f"context {arguments.id}: no PDF yet, the report needs phase 1 (overview)")
else:
    output = config.LOCAL_DATA_DIR / "report.pdf"
    output.write_bytes(render(report))
    print(f"context {arguments.id}: {Path(output).resolve()}")
