import logging

from report_generator.evidence.service import plain
from report_generator.llm import service as llm
from report_generator.sections.phase_00_profile import prompts
from report_generator.sections.phase_00_profile.schemas import Check, Fact

log = logging.getLogger(__name__)


def quoted(facts: list[Fact], material: str) -> list[Fact]:
    """Facts on a known topic whose quote appears in the material, word for word."""
    text = plain(material)
    kept = [fact for fact in facts if fact.topic in prompts.TOPICS and (quote := plain(fact.quote)) and quote in text]
    for fact in facts:
        if fact not in kept:
            log.info("profile: dropped %s %r, its quote is not in the source", fact.topic, fact.value)
    return kept


def supported(facts: list[Fact], name: str) -> list[Fact]:
    """Facts whose quote says what the fact claims: a quote can be real and still not mean it, e.g. a thanked
    institution filed as a partner or a dataset the project only uses filed as its output."""
    if not facts:
        return []
    listed = "\n".join(f'{number}. {fact.topic}: {fact.value} — "{fact.quote}"' for number, fact in enumerate(facts, 1))
    task = prompts.CHECK_TASK.format(name=name, topics=topics(), facts=listed)
    rejected = {it.number: it.reason for it in llm.complete([{"role": "user", "content": task}], Check).rejected}
    for number, reason in rejected.items():
        if 0 < number <= len(facts):
            log.info("profile: dropped %s %r, %s", facts[number - 1].topic, facts[number - 1].value, reason)
    return [fact for number, fact in enumerate(facts, 1) if number not in rejected]


def topics(skip: set[str] = frozenset()) -> str:
    return "\n".join(f"  - {topic}: {meaning}" for topic, meaning in prompts.TOPICS.items() if topic not in skip)
