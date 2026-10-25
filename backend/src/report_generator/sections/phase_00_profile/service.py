import logging

from report_generator.evidence.service import plain, separate_pages
from report_generator.llm import service as llm
from report_generator.llm import web
from report_generator.retrieval.schemas import Document
from report_generator.sections.phase_00_profile import prompts
from report_generator.sections.phase_00_profile.schemas import Check, Fact, Findings, Profile, ProjectPage, Reading

log = logging.getLogger(__name__)


def build(documents: list[Document], title: str, url: str | None) -> Profile:
    """Facts from the documents first, then the web only for the gaps, starting from the project page."""
    material = separate_pages(documents)
    task = prompts.DOCUMENTS_TASK.format(title=title, topics=topics(), documents=material)
    reading = llm.complete([{"role": "user", "content": task}], Reading)
    facts = quoted(reading.facts, material)
    name = next((fact.value for fact in facts if fact.topic == "name"), title)
    known = "\n".join(map(line, facts)) or "none"

    stated = next((fact.value for fact in facts if fact.topic == "website" and fact.value.startswith("http")), None)
    website, seen = url or stated, {}
    if not website:
        page, seen = web.research(prompts.PAGE_TASK.format(name=name, known=known), ProjectPage, 4)
        website = page.url if web.shown(page.url, web.results_text(seen).casefold()) else None
    page = web.extract(website) if website else ""

    task = prompts.WEB_TASK.format(
        name=name,
        gaps=topics(skip={fact.topic for fact in facts}) or "  none",
        topic_names=", ".join(prompts.TOPICS),
        known=known,
        url=website or "(none found)",
        page=page or "(none)",
    )
    findings, more = web.research(task, Findings, 10)
    facts = supported(facts + quoted(findings.facts, page + web.results_text(seen | more)), name)
    known_topics = {fact.topic for fact in facts} | ({"website"} if website else set())
    unknown = [topic for topic in prompts.TOPICS if topic not in known_topics]
    log.info("profile: %d facts, unknown: %s", len(facts), ", ".join(unknown) or "nothing")
    return Profile(documents=reading.documents, website=website, facts=facts, gaps=unknown)


def sheet(profile: Profile) -> str:
    """The fact sheet as material for the later phases."""
    return prompts.SHEET.format(
        documents="\n".join(f"- {source.name}: {source.kind}, {source.about}" for source in profile.documents),
        website=profile.website or "unknown",
        facts="\n".join(map(line, profile.facts)) or "none",
        gaps=", ".join(profile.gaps) or "nothing",
    )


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
    listed = "\n".join(f'{number}. {fact.topic}: {fact.value} — "{fact.quote}"' for number, fact in enumerate(facts, 1))
    task = prompts.CHECK_TASK.format(name=name, topics=topics(), facts=listed)
    rejected = {it.number: it.reason for it in llm.complete([{"role": "user", "content": task}], Check).rejected}
    for number, reason in rejected.items():
        if 0 < number <= len(facts):
            log.info("profile: dropped %s %r, %s", facts[number - 1].topic, facts[number - 1].value, reason)
    return [fact for number, fact in enumerate(facts, 1) if number not in rejected]


def topics(skip: set[str] = frozenset()) -> str:
    return "\n".join(f"  - {topic}: {meaning}" for topic, meaning in prompts.TOPICS.items() if topic not in skip)


def line(fact: Fact) -> str:
    return f'- {fact.topic}: {fact.value} [{fact.source}] "{fact.quote}"'
