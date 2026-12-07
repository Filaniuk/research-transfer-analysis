import logging
import re

from report_generator.llm import service as llm
from report_generator.sections import prompts
from report_generator.sections.schemas import Glossary, Term
from report_generator.sections.utils import EVERYDAY, JARGON, explained

log = logging.getLogger(__name__)


def fit(fields: list[tuple[object, str, int]]) -> None:
    """Shortens each text that is over its word limit."""
    texts = llm.condense([(getattr(owner, name), words) for owner, name, words in fields])
    for (owner, name, _), text in zip(fields, texts):
        setattr(owner, name, text)


def glossary(entries: list[Term], texts: str, skip: str = "", limit: int = 5, prose: str | None = None) -> list[Term]:
    """The terms the texts use, each once and explained; the model explains missing jargon."""
    prose = prose or texts
    entries = [entry for entry in entries if entry.term.casefold() not in EVERYDAY]
    known = {entry.term.casefold() for entry in entries} | set(re.findall(r"\w+", skip.casefold()))
    missing = [word for word in dict.fromkeys(JARGON.findall(prose)) if word.casefold() not in known | EVERYDAY]
    if missing:
        log.info("glossary: explaining %s", missing)
        task = prompts.GLOSSARY_TASK.format(terms="\n".join(missing), texts=prose)
        entries = entries + llm.complete([{"role": "user", "content": task}], Glossary, thinking=False).terms
    terms = list({entry.term.casefold(): entry for entry in explained(entries, texts)}.values())[:limit]
    fit([(entry, "explanation", 12) for entry in terms])
    return terms
