import logging

from report_generator.context.schemas import Context
from report_generator.llm import service as llm
from report_generator.llm import web
from report_generator.llm.utils import results_text
from report_generator.report.schemas import Report
from report_generator.sections.phase_00_profile import prompts
from report_generator.sections.phase_00_profile.schemas import Check, Fact, Findings, Profile, Reading
from report_generator.sections.phase_00_profile.utils import own_facts, quoted, topics
from report_generator.sections.utils import line, separate_pages, within_budget

log = logging.getLogger(__name__)

TOPIC = (
    "project acronym period funding programme budget coordinator partner team website goal objective output status "
    "Projekt Laufzeit Förderung Förderkennzeichen Fördersumme Koordinator Verbund Partner Ziele Ergebnisse Stand"
)
WEB_SEARCHES = 30


def build(context: Context, report: Report) -> Profile:
    """Collects facts from the documents, then searches the web for the gaps."""
    material = separate_pages(context.documents)
    budgeted = within_budget(context.documents, TOPIC)
    stored = context.project_page if context.project_url else None
    task = prompts.DOCUMENTS_TASK.format(
        title=context.title,
        topics=topics(),
        url=context.project_url or "",
        page=stored or "(none)",
        documents=budgeted,
    )
    messages = [{"role": "user", "content": task}]
    reading = llm.complete(messages, Reading)
    if context.documents and not reading.documents:
        log.warning("profile: the reading lists no document, asking again")
        messages += [
            {"role": "assistant", "content": reading.model_dump_json()},
            {"role": "user", "content": prompts.DOCUMENTS_AGAIN},
        ]
        reading = llm.complete(messages, Reading)
    log.info("profile: the project's own documents: %s", [it.name for it in reading.documents if it.own])
    facts = supported(quoted(own_facts(reading.facts, reading.documents), material), context.title)
    name = next((fact.value for fact in facts if fact.topic == "name"), context.title)
    known = "\n".join(map(line, facts)) or "none"

    # older contexts may name the project page only in their documents
    stated = next((fact.value for fact in facts if fact.topic == "website" and fact.value.startswith("http")), None)
    website = context.project_url or stated
    page = stored if stored and website == context.project_url else web.extract(website) if website else ""

    task = prompts.WEB_TASK.format(
        name=name,
        gaps=topics(skip={fact.topic for fact in facts}) or "  none",
        topic_names=", ".join(prompts.TOPICS),
        known=known,
        url=website or "(none found)",
        page=page or "(none)",
    )
    findings, more = web.research(task, Findings, WEB_SEARCHES)
    facts += supported(quoted(findings.facts, page + results_text(more)), name)
    found = {fact.topic for fact in facts} | ({"website"} if website else set())
    unknown = [topic for topic in prompts.TOPICS if topic not in found]
    log.info("profile: %d facts, unknown: %s", len(facts), ", ".join(unknown) or "nothing")
    return Profile(documents=reading.documents, website=website, facts=facts, gaps=unknown)


def supported(facts: list[Fact], name: str) -> list[Fact]:
    """Keeps facts whose quote really says what the fact claims."""
    if not facts:
        return []
    listed = "\n".join(f'{number}. {fact.topic}: {fact.value} — "{fact.quote}"' for number, fact in enumerate(facts, 1))
    task = prompts.CHECK_TASK.format(name=name, topics=topics(), facts=listed)
    rejected = {it.number: it.reason for it in llm.complete([{"role": "user", "content": task}], Check).rejected}
    for number, reason in rejected.items():
        if 0 < number <= len(facts):
            log.info("profile: dropped %s %r, %s", facts[number - 1].topic, facts[number - 1].value, reason)
    return [fact for number, fact in enumerate(facts, 1) if number not in rejected]
