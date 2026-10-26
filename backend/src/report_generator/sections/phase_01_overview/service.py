import logging
from concurrent.futures import ThreadPoolExecutor

from report_generator import config
from report_generator.context.schemas import Context
from report_generator.evidence.service import separate_pages
from report_generator.llm import web
from report_generator.llm.utils import results_text, shown
from report_generator.report.schemas import Report
from report_generator.sections.phase_01_overview import prompts
from report_generator.sections.phase_01_overview.schemas import Contact, Institution, Kpis, Overview, Person
from report_generator.sections.phase_01_overview.utils import checked, period_of, verified_email, verified_linkedin
from report_generator.sections.utils import fit, sheet

log = logging.getLogger(__name__)

MIN_KPIS, MAX_KPIS, MAX_LEADS, MAX_INSTITUTIONS = 3, 5, 6, 9


def build(context: Context, report: Report) -> Overview:
    """Page 1 from the user context, the fact sheet and the web; KPIs, period, emails and links must appear there."""
    material, facts = separate_pages(context.documents), sheet(report.profile)
    overview, seen = web.research(prompts.OVERVIEW_TASK.format(profile=facts, documents=material), Overview, 5)
    material += facts + results_text(seen)
    log.info("overview: model proposed %d KPIs", len(overview.kpis))
    kpis = checked(overview.kpis, material)
    if len(kpis) < MIN_KPIS:
        more, seen = web.research(prompts.KPI_TASK.format(project=overview.title, material=material), Kpis, 3)
        material += results_text(seen)
        labels = {kpi.label.casefold() for kpi in kpis}
        kpis += [kpi for kpi in checked(more.kpis, material) if kpi.label.casefold() not in labels]
    overview.kpis = kpis[:MAX_KPIS]
    # the fact sheet's period when the model leaves it out
    stated = [overview.period, *(fact.value for fact in report.profile.facts if fact.topic == "period")]
    overview.period = next(filter(None, (period_of(text, material) for text in stated)), None)
    overview.website = report.profile.website
    fit([(overview, "title", 5), (overview, "subtitle", 7), *[(it, "description", 5) for it in overview.institutions]])
    with ThreadPoolExecutor(config.LLM_WORKERS) as pool:
        leads = pool.map(lambda lead: person(lead, overview.title, material), overview.leads[:MAX_LEADS])
        partners = pool.map(
            lambda it: institution(it, overview.title, material), overview.institutions[:MAX_INSTITUTIONS]
        )
        overview.leads, overview.institutions = list(leads), list(partners)
    return overview


def person(lead: Person, project: str, material: str) -> Person:
    task = prompts.PERSON_TASK.format(
        name=lead.name, institution=lead.institution or "institution unknown", project=project
    )
    found, text = lookup(task, material, max_searches=5)
    return lead.model_copy(
        update={
            "institution": lead.institution or found.institution,
            "position": found.position or lead.position,
            "email": verified_email(text, lead.email, found.email),
            "linkedin": verified_linkedin(text, lead.linkedin, found.linkedin),
            "page": found.page if shown(found.page, text) else None,
        }
    )


def institution(partner: Institution, project: str, material: str) -> Institution:
    found, text = lookup(prompts.INSTITUTION_TASK.format(name=partner.name, project=project), material, max_searches=3)
    return partner.model_copy(update={"email": verified_email(text, partner.email, found.email)})


def lookup(task: str, material: str, max_searches: int) -> tuple[Contact, str]:
    found, seen = web.research(task, Contact, max_searches)
    return found, (material + results_text(seen)).casefold()
