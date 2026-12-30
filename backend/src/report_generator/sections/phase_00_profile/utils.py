import logging
import re
import unicodedata

from report_generator.retrieval.schemas import Document
from report_generator.sections.phase_00_profile import prompts
from report_generator.sections.phase_00_profile.schemas import Concept, Fact, Source
from report_generator.sections.utils import plain, verbatim, whole, words

log = logging.getLogger(__name__)

PARTNER_TOPICS = ("coordinator", "partners")
ROLE = re.compile(r"\s*[(;|]|\s[–—-]\s")


def authored(sources: list[Source], documents: list[Document], facts: list[Fact]) -> list[Source]:
    """Marks documents whose first page names a team member as own, adding ones the reading left out."""
    team = [fact.value for fact in facts if fact.topic == "team"]
    listed = {plain(it.name): it for it in sources}
    added = []
    for document in documents:
        source = listed.get(plain(document.name))
        page = document.pages[0].text if document.pages else ""
        member = next((name for name in team if named(name, page)), None)
        if source and source.own or not member:
            continue
        log.info("profile: %s counts as the project's own, it names %s of the team", document.name, member)
        if source:
            source.own = True
        else:
            added.append(Source(name=document.name, kind="other", about="by the project's team", own=True))
    return [*sources, *added]


def named(name: str, text: str) -> bool:
    """Whether the text names the person by first and last name."""
    name = ROLE.split(name)[0]
    before = name.split(",")[0]
    name = before if len(words(before)) > 1 else name
    kept = words(name)
    tokens = [word.casefold() for word in re.findall(r"[^\W\d_]{2,}", name) if word.casefold() in kept]
    if len(tokens) < 2:
        return False
    first, last = re.escape(tokens[0]), re.escape(tokens[-1])
    pattern = rf"(?<![^\W\d_])(?:{first}\W+(?:[^\W\d_]\.?\W+){{0,2}}{last}|{last},\s*{first})(?![^\W\d_])"
    return bool(re.search(pattern, unicodedata.normalize("NFKC", text).casefold()))


def grounded(concept: Concept, material: str) -> Concept:
    """The concept without what its quotes do not show."""
    text = plain(material)
    parts = []
    for part in concept.parts:
        if not verbatim(part.quote, text):
            log.info("profile: dropped concept part %r, its quote is not in the source", part.name)
            continue
        if part.tool and not whole(part.tool, material):
            log.info("profile: dropped tool %r of concept part %r, not in the source", part.tool, part.name)
            part.tool = ""
        parts.append(part)
    flow, flow_quote = concept.flow, concept.flow_quote
    if flow_quote and not verbatim(flow_quote, text):
        log.info("profile: dropped the concept's flow, its quote is not in the source")
        flow, flow_quote = "", ""
    novelty, novelty_quote = concept.novelty, concept.novelty_quote
    if not verbatim(novelty_quote, text):
        log.info("profile: dropped the concept's novelty %r, no quote in the source states it", novelty)
        novelty, novelty_quote = "", ""
    tools = [tool for tool in dict.fromkeys([*concept.tools, *(part.tool for part in parts)]) if whole(tool, material)]
    return Concept(
        parts=parts, flow=flow, flow_quote=flow_quote, novelty=novelty, novelty_quote=novelty_quote, tools=tools
    )


def missing(concept: Concept, facts: list[Fact]) -> list[str]:
    """The partners no part of the concept belongs to."""
    partners = dict.fromkeys(fact.value for fact in facts if fact.topic in PARTNER_TOPICS)
    return [partner for partner in partners if not any(same(part.partner, partner) for part in concept.parts)]


def same(name: str, other: str) -> bool:
    """Whether two institution names mean the same."""
    one, two = plain(name), plain(other)
    return bool(one and two) and (one in two or two in one)


def merged(draft: Concept, revised: Concept) -> Concept:
    """The revised concept, filled in from the draft."""
    update = {"tools": list(dict.fromkeys([*draft.tools, *revised.tools]))}
    if len(revised.parts) < len(draft.parts):
        log.info("profile: the web research lost concept parts, the draft is kept")
        return draft.model_copy(update=update)
    if not revised.flow:
        update |= {"flow": draft.flow, "flow_quote": draft.flow_quote}
    if not revised.novelty:
        update |= {"novelty": draft.novelty, "novelty_quote": draft.novelty_quote}
    return revised.model_copy(update=update)


def quoted(facts: list[Fact], material: str) -> list[Fact]:
    """Keeps facts whose quote stands word for word in the material."""
    text = plain(material)
    kept = [fact for fact in facts if fact.topic in prompts.TOPICS and verbatim(fact.quote, text)]
    for fact in facts:
        if fact not in kept:
            log.info("profile: dropped %s %r, its quote is not in the source", fact.topic, fact.value)
    return kept


def own_facts(facts: list[Fact], documents: list[Source]) -> list[Fact]:
    """Drops facts taken from background documents."""
    background = [it.name.strip().casefold() for it in documents if not it.own]
    kept = []
    for fact in facts:
        if any(fact.source.strip().casefold().startswith(name) for name in background):
            log.info("profile: dropped %s %r, its source %s is about others", fact.topic, fact.value, fact.source)
        else:
            kept.append(fact)
    return kept


def topics(skip: set[str] = frozenset()) -> str:
    return "\n".join(f"  - {topic}: {meaning}" for topic, meaning in prompts.TOPICS.items() if topic not in skip)
