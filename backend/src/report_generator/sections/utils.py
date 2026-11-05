import logging
import re

from report_generator.evidence.service import plain
from report_generator.llm import service as llm
from report_generator.sections import prompts as section_prompts
from report_generator.sections.phase_00_profile import prompts
from report_generator.sections.phase_00_profile.schemas import Fact, Profile
from report_generator.sections.phase_02_introduction.schemas import Glossary, Term

log = logging.getLogger(__name__)

# abbreviations (IFC), joined-up names (SuperGlue) and names with digits (YOLOv11)
JARGON = re.compile(r"\b(?:[A-ZÄÖÜ]{2,}s?|[A-Za-z]*[a-z][A-Z]\w*|[A-Za-z]+\d\w*)\b")
EVERYDAY = {"ki", "eu", "usa", "gps", "pdf", "it", "tv", "co2", "gmbh", "ag", "kg", "se"}


def sheet(profile: Profile) -> str:
    """The fact sheet as material for the sections after it."""
    return prompts.SHEET.format(
        documents="\n".join(f"- {source.name}: {source.kind}, {source.about}" for source in profile.documents),
        website=profile.website or "unknown",
        facts="\n".join(map(line, profile.facts)) or "none",
        gaps=", ".join(profile.gaps) or "nothing",
    )


def line(fact: Fact) -> str:
    return f'- {fact.topic}: {fact.value} [{fact.source}] "{fact.quote}"'


def verbatim(quote: str, text: str) -> bool:
    """Whether the quote is in the text, already passed through plain()."""
    return bool(plain(quote)) and plain(quote) in text


def fit(fields: list[tuple[object, str, int]]) -> None:
    """Rewrites each (owner, attribute, words) text over its word limit, never cut with '…'."""
    texts = llm.condense([(getattr(owner, name), words) for owner, name, words in fields])
    for (owner, name, _), text in zip(fields, texts):
        setattr(owner, name, text)


def glossary(entries: list[Term], texts: str, skip: str = "", limit: int = 5, prose: str | None = None) -> list[Term]:
    """The terms the texts use, each once; jargon in the prose (default: texts) no entry covers is explained by the
    model, names in skip are not."""
    prose = prose or texts
    known = {entry.term.casefold() for entry in entries} | set(re.findall(r"\w+", skip.casefold()))
    missing = [word for word in dict.fromkeys(JARGON.findall(prose)) if word.casefold() not in known | EVERYDAY]
    if missing:
        log.info("glossary: explaining %s", missing)
        task = section_prompts.GLOSSARY_TASK.format(terms="\n".join(missing), texts=prose)
        entries = entries + llm.complete([{"role": "user", "content": task}], Glossary).terms
    return list({entry.term.casefold(): entry for entry in explained(entries, texts)}.values())[:limit]


def explained(glossary: list[Term], texts: str) -> list[Term]:
    """The terms found in the texts, each set to the whole word written there, exact spelling first."""
    used = []
    for entry in glossary:
        pattern = rf"{re.escape(entry.term)}\w*"
        if entry.term and (word := re.search(pattern, texts) or re.search(pattern, texts, re.IGNORECASE)):
            entry.term = word.group()
            used.append(entry)
        else:
            log.info("glossary: dropped term %r, not in the texts", entry.term)
    return used
