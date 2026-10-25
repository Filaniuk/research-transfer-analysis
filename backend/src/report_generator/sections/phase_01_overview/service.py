import logging
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import unquote

from pydantic import BaseModel, Field

from report_generator import config
from report_generator.evidence.service import separate_pages
from report_generator.llm import service as llm
from report_generator.llm import web
from report_generator.retrieval.schemas import Document
from report_generator.sections.phase_00_profile.schemas import Profile
from report_generator.sections.phase_00_profile.service import sheet
from report_generator.sections.phase_01_overview import prompts
from report_generator.sections.phase_01_overview.schemas import Institution, Kpi, Overview, Person

log = logging.getLogger(__name__)

MIN_KPIS, MAX_KPIS, MAX_LEADS, MAX_INSTITUTIONS, MAX_SUBTITLE_WORDS = 3, 5, 6, 9, 7
KPI_VALUE = re.compile(r"[0-9][0-9.,]*\+?( ?(%|€|EUR|Euro|Mio\.?|Mrd\.?|Tsd\.?|Millionen|Milliarden))*", re.IGNORECASE)
PERIOD = re.compile(r"\d{2}/\d{4} – \d{2}/\d{4}")
DATE = re.compile(r"(?:\b\d{1,2}\.)?(\d{1,2})[./](\d{4})")
PROFILE = re.compile(r"linkedin\.com/(in|company|school|showcase)/")


class Kpis(BaseModel):
    kpis: list[Kpi]


class Contact(BaseModel):
    institution: str | None = None
    position: str | None = None
    email: str | None = Field(None, description="Exactly as shown in the search results")
    linkedin: str | None = Field(None, description="LinkedIn URL exactly as given in the search results")
    page: str | None = Field(None, description="Their staff or contact page, URL exactly as in the search results")


def build(documents: list[Document], profile: Profile) -> Overview:
    """Page 1 from the user context and the web; KPIs, period, emails and links must appear in the material."""
    material, facts = separate_pages(documents), sheet(profile)
    overview, seen = web.research(prompts.OVERVIEW_TASK.format(profile=facts, documents=material), Overview, 5)
    material += facts + web.results_text(seen)
    # checked here, not in the schema: a bad field is dropped instead of failing the whole answer
    log.info("overview: model proposed %d KPIs", len(overview.kpis))
    kpis = checked(overview.kpis, material)
    if len(kpis) < MIN_KPIS:
        more, seen = web.research(prompts.KPI_TASK.format(project=overview.title, material=material), Kpis, 3)
        material += web.results_text(seen)
        labels = {kpi.label.casefold() for kpi in kpis}
        kpis += [kpi for kpi in checked(more.kpis, material) if kpi.label.casefold() not in labels]
    overview.kpis = kpis[:MAX_KPIS]
    # the fact sheet's period when the model leaves it out
    stated = [overview.period, *(fact.value for fact in profile.facts if fact.topic == "period")]
    overview.period = next(filter(None, (period_of(text, material) for text in stated)), None)
    overview.website = profile.website
    # too long is rewritten by the model, never cut
    texts = [(overview.title, 5), (overview.subtitle, MAX_SUBTITLE_WORDS)]
    overview.title, overview.subtitle, *descriptions = llm.condense(
        texts + [(it.description, 5) for it in overview.institutions]
    )
    for partner, description in zip(overview.institutions, descriptions):
        partner.description = description
    with ThreadPoolExecutor(config.LLM_WORKERS) as pool:
        leads = pool.map(lambda lead: person(lead, overview.title, material), overview.leads[:MAX_LEADS])
        partners = pool.map(
            lambda it: institution(it, overview.title, material), overview.institutions[:MAX_INSTITUTIONS]
        )
        overview.leads, overview.institutions = list(leads), list(partners)
    return overview


def person(lead: Person, project: str, material: str) -> Person:
    found, text = lookup(prompts.PERSON_TASK.format(name=lead.name, project=project), material, max_searches=5)
    return lead.model_copy(
        update={
            "institution": lead.institution or found.institution,
            "position": found.position or lead.position,
            "email": verified_email(text, lead.email, found.email),
            "linkedin": verified_linkedin(text, lead.linkedin, found.linkedin),
            "page": found.page if web.shown(found.page, text) else None,
        }
    )


def institution(partner: Institution, project: str, material: str) -> Institution:
    found, text = lookup(prompts.INSTITUTION_TASK.format(name=partner.name, project=project), material, max_searches=3)
    return partner.model_copy(update={"email": verified_email(text, partner.email, found.email)})


def lookup(task: str, material: str, max_searches: int) -> tuple[Contact, str]:
    found, seen = web.research(task, Contact, max_searches)
    return found, (material + web.results_text(seen)).casefold()


def period_of(text: str | None, material: str) -> str | None:
    """'01.09.2024 - 31.08.2028' and '09/2024 – 08/2028' both as '09/2024 – 08/2028', if its years are in the material."""
    period = " – ".join(f"{int(month):02}/{year}" for month, year in DATE.findall(text or ""))
    return (
        period if PERIOD.fullmatch(period) and all(year in material for year in re.findall(r"\d{4}", period)) else None
    )


def checked(kpis: list[Kpi], material: str) -> list[Kpi]:
    """Numbers only, and the number must appear in the documents or search results."""
    kept = []
    for kpi in kpis:
        number = re.match(r"[0-9][0-9.,]*[0-9]|[0-9]", kpi.value.strip())
        spellings = {number.group(), number.group().translate(str.maketrans(",.", ".,"))} if number else set()
        if KPI_VALUE.fullmatch(kpi.value.strip()) and any(spelling in material for spelling in spellings):
            kept.append(kpi)
        else:
            log.info("overview: dropped KPI %s = %r (source %s)", kpi.label, kpi.value, kpi.source)
    return kept


def verified_email(text: str, *candidates: str | None) -> str | None:
    return next((email for email in candidates if email and email.casefold() in text), None)


def verified_linkedin(text: str, *candidates: str | None) -> str | None:
    """Only profile or organization pages (not posts) that appear in what the model was given; decoded to read
    linkedin.com/in/andré-dürr instead of andr%C3%A9-d%C3%BCrr."""
    url = next((url for url in candidates if url and PROFILE.search(url) and url.casefold() in text), None)
    return unquote(url) if url else None
