import logging
import re
from concurrent.futures import ThreadPoolExecutor

from pydantic import BaseModel, Field

from report_generator import config
from report_generator.evidence.service import separate_pages
from report_generator.llm import web
from report_generator.retrieval.schemas import Document
from report_generator.sections.phase_01_overview.schemas import Institution, Kpi, Overview, Person

log = logging.getLogger(__name__)

MIN_KPIS, MAX_KPIS, MAX_LEADS, MAX_INSTITUTIONS, MAX_SUBTITLE_WORDS = 3, 5, 6, 9, 7
KPI_VALUE = re.compile(r"[0-9][0-9.,]*\+?( ?(%|€|EUR|Euro|Mio\.?|Mrd\.?|Tsd\.?|Millionen|Milliarden))*", re.IGNORECASE)
PERIOD = re.compile(r"\d{2}/\d{4} – \d{2}/\d{4}")
PROFILE = re.compile(r"linkedin\.com/(in|company|school|showcase)/")

OVERVIEW_TASK = """Write page 1 of a German research report about the project described in the documents below.

- subtitle: the essence of the project in 5 to 7 words, a phrase, not a sentence; never about this report.
- kpis: 3 to 5 performance indicators of this project, numbers only: e.g. funding, number of partners, publications,
  team members, prototypes, participants. Never dates, durations, states or levels like TRL. Only numbers stated in the
  documents or search results, exactly as written; never estimate, round or compute. source: document name and page,
  or the URL.
- period: the project duration as 'MM/YYYY – MM/YYYY', null if not stated.
- leads: only natural persons who lead the project, with their institution and position; null if not stated.
- institutions: the universities and companies participating in this project (not in other projects the documents
  mention), coordinator first, at most 9; coordinator: true only for the institution the sources name as coordinator,
  false for all if none is named; description: what the institution does in general, its field, in at most 5 words,
  never its role in the project (not 'Projektpartner').
- Search the web only for what the documents lack, e.g. funding, duration, leads or partners.
- All text in German.

# Documents
{documents}"""

KPI_TASK = """Find 3 to 5 performance indicators of the project "{project}", numbers only: e.g. total budget, EU
funding, number of partners, countries, publications, team members, prototypes. Never dates, durations, states or
levels like TRL. Use the material below and the web; only numbers stated there, exactly as written, never estimated or
computed. All labels in German.

# Material
{material}"""

PERSON_TASK = """Find the official email address and the LinkedIn profile of {name}, who leads the project "{project}".
Also give the one institution (university or company) they lead it from and their position there. Prefer the official
staff or project page. Return null for anything the search results do not show; never construct an email address and
never pick a profile of a different person with the same name."""

INSTITUTION_TASK = """Find the official LinkedIn page and a general contact email of the organization "{name}", a
partner in the project "{project}". Return null for anything the search results do not show; never construct an email
address."""


class Kpis(BaseModel):
    kpis: list[Kpi]


class Contact(BaseModel):
    institution: str | None = None
    position: str | None = None
    email: str | None = Field(None, description="Exactly as shown in the search results")
    linkedin: str | None = Field(None, description="LinkedIn URL exactly as given in the search results")


def build(documents: list[Document]) -> Overview:
    """Page 1 from the user context and the web; KPIs, period, emails and links must appear in the material."""
    material = separate_pages(documents)
    overview, seen = web.research(OVERVIEW_TASK.format(documents=material), Overview)
    material += results_text(seen)
    # checked here, not in the schema: a bad field is dropped instead of failing the whole answer
    log.info("overview: model proposed %d KPIs", len(overview.kpis))
    kpis = checked(overview.kpis, material)
    if len(kpis) < MIN_KPIS:
        more, seen = web.research(KPI_TASK.format(project=overview.title, material=material), Kpis, max_searches=2)
        material += results_text(seen)
        labels = {kpi.label.casefold() for kpi in kpis}
        kpis += [kpi for kpi in checked(more.kpis, material) if kpi.label.casefold() not in labels]
    overview.kpis = kpis[:MAX_KPIS]
    period = (overview.period or "").replace(" - ", " – ")
    in_material = all(year in material for year in re.findall(r"\d{4}", period))
    overview.period = period if PERIOD.fullmatch(period) and in_material else None
    words = overview.subtitle.split()
    if len(words) > MAX_SUBTITLE_WORDS + 2:
        overview.subtitle = " ".join(words[:MAX_SUBTITLE_WORDS]).rstrip(",;:") + " …"
    for partner in overview.institutions:
        partner.description = " ".join(partner.description.split()[:5])
    with ThreadPoolExecutor(config.LLM_WORKERS) as pool:
        leads = pool.map(lambda lead: person(lead, overview.title, material), overview.leads[:MAX_LEADS])
        partners = pool.map(
            lambda it: institution(it, overview.title, material), overview.institutions[:MAX_INSTITUTIONS]
        )
        overview.leads, overview.institutions = list(leads), list(partners)
    return overview


def person(lead: Person, project: str, material: str) -> Person:
    found, text = lookup(PERSON_TASK.format(name=lead.name, project=project), material, max_searches=3)
    return lead.model_copy(
        update={
            "institution": lead.institution or found.institution,
            "position": lead.position or found.position,
            "email": verified_email(text, lead.email, found.email),
            "linkedin": verified_linkedin(text, lead.linkedin, found.linkedin),
        }
    )


def institution(partner: Institution, project: str, material: str) -> Institution:
    found, text = lookup(INSTITUTION_TASK.format(name=partner.name, project=project), material, max_searches=1)
    return partner.model_copy(
        update={
            "email": verified_email(text, partner.email, found.email),
            "linkedin": verified_linkedin(text, partner.linkedin, found.linkedin),
        }
    )


def lookup(task: str, material: str, max_searches: int) -> tuple[Contact, str]:
    found, seen = web.research(task, Contact, max_searches=max_searches)
    return found, (material + results_text(seen)).casefold()


def results_text(seen: dict[str, dict]) -> str:
    return "\n".join(f"{url} {result['content']}" for url, result in seen.items())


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
    """Only profile or organization pages (not posts) that appear in what the model was given."""
    return next((url for url in candidates if url and PROFILE.search(url) and url.casefold() in text), None)
