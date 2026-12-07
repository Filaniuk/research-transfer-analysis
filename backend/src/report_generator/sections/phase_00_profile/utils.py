import logging

from report_generator.sections.phase_00_profile import prompts
from report_generator.sections.phase_00_profile.schemas import Fact, Source
from report_generator.sections.utils import plain, verbatim

log = logging.getLogger(__name__)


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
