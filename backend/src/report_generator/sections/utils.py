import logging
import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import NamedTuple

from report_generator import config
from report_generator.evidence.service import plain
from report_generator.llm import service as llm
from report_generator.llm.utils import shown
from report_generator.sections import prompts as section_prompts
from report_generator.sections.phase_00_profile import prompts
from report_generator.sections.phase_00_profile.schemas import Fact, Profile
from report_generator.sections.phase_02_introduction.schemas import Glossary, Term

log = logging.getLogger(__name__)

# abbreviations (IFC), joined-up names (SuperGlue) and names with digits (YOLOv11)
JARGON = re.compile(r"\b(?:[A-ZÄÖÜ]{2,}s?|[A-Za-z]*[a-z][A-Z]\w*|[A-Za-z]+\d\w*)\b")
EVERYDAY = set(
    "ki eu usa gps pdf it tv co2 gmbh ag kg se deep-tech deeptech spin-off spin-offs start-up start-ups startup startups".split()
) | {"deep tech"}
EU = set("AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE".split())
EUROPE = EU | set("AD AL BA BY CH GB IS LI MC MD ME MK NO RS SM UA VA".split())
MIN_PART = 6
HEADER_CHARS = 300
CONTEXT_CHARS = 300


class Source(NamedTuple):
    """A text to quote from and where it stands; body is a document page's own text, without header and visuals."""

    text: str
    url: str = ""
    document: str = ""
    page: int = 0
    body: str = ""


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


def continued(quote: str, page: str, after: str) -> bool:
    """Whether the quote runs off the end of the page and goes on at the top of the next, below a running header at
    most; all through plain()."""
    for cut in range(len(quote) - MIN_PART, MIN_PART - 1, -1):
        if page.endswith(quote[:cut]):
            return quote[cut:] in after[: HEADER_CHARS + len(quote)]
    return False


def surroundings(text: str, quote: str) -> str:
    """How the text begins and the passage around the quote, for a review of what the quote is about."""
    flat = " ".join(text.split())
    at = flat.casefold().find(" ".join(quote.split()).casefold())
    passage = flat[max(0, at - CONTEXT_CHARS) : at + len(quote) + CONTEXT_CHARS] if at >= 0 else ""
    return f'Page begins: "{flat[:200]}"\n   Passage: "{passage}"'


def sourced(name: str, url: str, found: str, own: list[str]) -> bool:
    """A named search result that is not the project or one of its partners."""
    own_name = any(it and it.casefold() in name.casefold() for it in own)
    return bool(name.strip()) and shown(url, found) and not own_name


def batches(sources: list[Source], chars: int) -> list[list[Source]]:
    """The sources in groups of at most chars characters of text, a longer source alone."""
    groups: list[list[Source]] = []
    size = 0
    for source in sources:
        if not groups or size + len(source.text) > chars:
            groups.append([])
            size = 0
        groups[-1].append(source)
        size += len(source.text)
    return groups


def in_parallel[T, R](function: Callable[[T], R], items: list[T]) -> list[R]:
    """function of every item, LLM_WORKERS at a time, in the items' order."""
    with ThreadPoolExecutor(config.LLM_WORKERS) as pool:
        return list(pool.map(function, items))


def pieces(text: str, chars: int) -> list[str]:
    """The text in parts of whole lines, each at most chars long unless one line alone is longer."""
    parts = [""]
    for line in text.splitlines(keepends=True):
        if parts[-1] and len(parts[-1]) + len(line) > chars:
            parts.append("")
        parts[-1] += line
    return [part for part in parts if part.strip()]


def fit(fields: list[tuple[object, str, int]]) -> None:
    """Rewrites each (owner, attribute, words) text over its word limit, never cut with '…'."""
    texts = llm.condense([(getattr(owner, name), words) for owner, name, words in fields])
    for (owner, name, _), text in zip(fields, texts):
        setattr(owner, name, text)


def glossary(entries: list[Term], texts: str, skip: str = "", limit: int = 5, prose: str | None = None) -> list[Term]:
    """The terms the texts use, each once; jargon in the prose (default: texts) no entry covers is explained by the
    model, names in skip are not."""
    prose = prose or texts
    entries = [entry for entry in entries if entry.term.casefold() not in EVERYDAY]
    known = {entry.term.casefold() for entry in entries} | set(re.findall(r"\w+", skip.casefold()))
    missing = [word for word in dict.fromkeys(JARGON.findall(prose)) if word.casefold() not in known | EVERYDAY]
    if missing:
        log.info("glossary: explaining %s", missing)
        task = section_prompts.GLOSSARY_TASK.format(terms="\n".join(missing), texts=prose)
        entries = entries + llm.complete([{"role": "user", "content": task}], Glossary, thinking=False).terms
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
