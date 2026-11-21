import functools
import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from pydantic import ValidationError

from report_generator.context.schemas import Context
from report_generator.evidence.service import separate_pages
from report_generator.llm import service as llm
from report_generator.llm import web
from report_generator.llm.utils import results_text
from report_generator.report.schemas import Report
from report_generator.sections.phase_01_overview import prompts
from report_generator.sections.phase_01_overview.schemas import (
    Institution,
    Overview,
    Participants,
    Partners,
    Person,
    Team,
)
from report_generator.sections.phase_01_overview.utils import (
    RANGE,
    card_email,
    checked,
    domain_email,
    domain_of,
    email_in,
    full_name,
    home_of,
    institution_by_email,
    known_institutions,
    known_people,
    linkedin_in,
    loads,
    mentions,
    page_html,
    period_of,
    person_page,
    plain_text,
    related,
    shown,
    spelled_as,
    staff_page,
    uncited,
    untitled,
    verified_email,
    website_in,
    words,
    works_at,
)
from report_generator.sections.utils import fit, sheet

log = logging.getLogger(__name__)

MAX_KPIS_FROM_MODEL = 2
MAX_LEADS, MAX_RESEARCHERS = 8, 14
DISCOVERY_SEARCHES, PARTNER_SEARCHES, RESULTS_PER_SEARCH = 12, 8, 8
STAFF_SEARCHES, SEARCHES_PER_LEAD, MAX_STAFF_SEARCHES = 4, 2, 16
CONTACT_RESULTS, PARALLEL_LOOKUPS, PARALLEL_CHECKS, STAFF_PAGE_RESULTS = 5, 4, 8, 5


def build(context: Context, report: Report) -> Overview:
    """Page 1; every name, figure and link must appear in the sources."""
    profile = report.profile
    material, facts = separate_pages(context.documents), sheet(profile)
    documents = material
    page = web.extract(profile.website) if profile.website else ""
    project = next((fact.value for fact in profile.facts if fact.topic == "name"), context.title)
    read = prompts.OVERVIEW_TASK.format(profile=facts, page=page or "none", documents=material)
    search = prompts.PARTICIPANTS_TASK.format(
        project=project, profile=facts, url=profile.website or "none", page=page or "none"
    )
    with ThreadPoolExecutor(2) as pool:
        reading = pool.submit(llm.complete, [{"role": "user", "content": read}], Overview)
        listing = pool.submit(authors, project, material)
        found, seen = web.research(search, Participants, DISCOVERY_SEARCHES, RESULTS_PER_SEARCH)
        overview, team = reading.result(), listing.result()
    overview.title = spelled_as(overview.title, material)
    quotes = "\n".join(fact.quote for fact in profile.facts)
    # fact quotes may come from the web
    own = (uncited(material) + page).casefold()
    material += quotes + page + results_text(seen)
    text = material.casefold()
    overview.leads = known_people([*overview.leads, *found.leads], text)[:MAX_LEADS]
    theirs = [Institution(name=it.institution, description="") for it in overview.leads if it.institution]
    institutions = [*overview.institutions, *found.institutions, *theirs]
    overview.institutions = known_institutions(institutions, text, overview.leads)
    with ThreadPoolExecutor(1) as pool:
        searching = pool.submit(colleagues, project, overview, profile.website, page)
        partners, also = web.research(
            prompts.PARTNERS_TASK.format(
                project=project,
                known=", ".join(it.name for it in overview.institutions) or "none",
                url=profile.website or "none",
                page=page or "none",
            ),
            Partners,
            PARTNER_SEARCHES,
            RESULTS_PER_SEARCH,
        )
        staff, more = searching.result()
    results = seen | more | also
    material += results_text(more | also)
    text = material.casefold()
    institutions = known_institutions([*overview.institutions, *partners.institutions], text, overview.leads)
    home = home_of(institutions, overview.leads)
    overview.institutions, overview.partners = shown(institutions, home)
    researchers = [*overview.researchers, *team, *found.researchers, *staff]
    everyone = known_people([*overview.leads, *researchers], text)
    related_ones = [it for it in everyone[len(overview.leads) :] if related(it, own, results, overview.title, home)]
    overview.researchers = related_ones[:MAX_RESEARCHERS]
    for person in [*overview.leads, *overview.researchers]:
        person.name = full_name(person.name, documents) or person.name
        mine = words(person.institution or "")
        person.institution = next((it.name for it in institutions if works_at(mine, it)), None) or person.institution
    stated = [
        overview.period,
        *(fact.value for fact in profile.facts if fact.topic == "period"),
        *RANGE.findall(page),
        *RANGE.findall(material),
    ]
    overview.period = next(filter(None, (period_of(it, material) for it in stated)), None)
    overview.website = profile.website
    overview.kpis = checked(overview.kpis, material)[:MAX_KPIS_FROM_MODEL]
    contact(overview, material)
    fit(
        [
            (overview, "title", 5),
            (overview, "subtitle", 7),
            *[(it, "description", 5) for it in overview.institutions],
            *[(it, "position", 5) for it in [*overview.leads, *overview.researchers] if it.position],
        ]
    )
    return overview


def authors(project: str, material: str) -> list[Person]:
    """Everyone the documents name; none if the call fails."""
    task = prompts.TEAM_TASK.format(project=project, documents=material)
    try:
        return llm.complete([{"role": "user", "content": task}], Team, thinking=False).people
    except (*llm.FAILED, ValidationError) as error:
        log.warning("overview: no authors from the documents (%r)", error)
        return []


def colleagues(project: str, overview: Overview, url: str | None, page: str) -> tuple[list[Person], dict[str, dict]]:
    """Staff of the leads' institution the web names with the project; more leads, more searches."""
    host = home_of(overview.institutions, overview.leads)
    task = prompts.STAFF_TASK.format(
        project=project,
        institution=host.name if host else "the coordinating institution",
        units=", ".join(host.units) if host and host.units else "unknown",
        leads=", ".join(it.name for it in overview.leads) or "unknown",
        url=url or "none",
        page=page or "none",
    )
    searches = min(MAX_STAFF_SEARCHES, STAFF_SEARCHES + SEARCHES_PER_LEAD * len(overview.leads))
    staff, seen = web.research(task, Team, searches, RESULTS_PER_SEARCH)
    for person in staff.people:
        person.institution = person.institution or (host.name if host else None)
    return staff.people, seen


def contact(overview: Overview, material: str) -> None:
    """One contact each, without the model: own page, else email, else LinkedIn, else a team list."""
    people = [*overview.leads, *overview.researchers]
    domain = domain_of(overview.website) if overview.website else None
    where, read = own_pages(people, domain) if domain else ([[] for _ in people], page_html)
    entries = [*(it for it in people if not it.page), *overview.institutions]
    with ThreadPoolExecutor(PARALLEL_LOOKUPS) as pool:
        found = list(
            pool.map(lambda it: list(web.gather(searches(it, overview.title), CONTACT_RESULTS).values()), entries)
        )
    text = material.casefold()
    for it, hits in zip(entries, found):
        if isinstance(it, Person):
            it.email = verified_email(text, it.email, name=it.name) or email_in(hits, it.name)
            it.linkedin = linkedin_in(hits, it.name)
        else:
            it.page = website_in(hits, it.name)
            it.email = verified_email(text, it.email) or domain_email(hits, it.name)
    host = home_of(overview.institutions, overview.leads)
    if host and not host.page and overview.website:
        host.page = web.home(overview.website)
    for it in overview.institutions:
        it.page = it.page if it.page and loads(it.page) else None
    for person, urls in zip(people, where):
        if person.page or person.email:
            continue
        lists_of = [url for url in urls if person_page(url) and mentions(plain_text(read(url)), person.name)]
        person.email = card_email(person.name, [read(url) for url in lists_of])
        person.page = None if person.email else next(iter(lists_of), None)
    for person in people:
        person.institution = institution_by_email(person, overview.institutions) or person.institution


def own_pages(people: list[Person], domain: str) -> tuple[list[list[str]], Callable[[str], str]]:
    """Each person's own page on the project's site; also the pages looked at and the reader."""
    with ThreadPoolExecutor(PARALLEL_CHECKS) as pool:
        found = list(pool.map(lambda it: web.searched(untitled(it.name), STAFF_PAGE_RESULTS, (domain,)), people))
        lists = list(dict.fromkeys(hit["url"] for hits in found for hit in hits if person_page(hit["url"])))
        read = functools.cache(page_html)
        urls = [[hit["url"] for hit in hits] + lists for hits in found]
        pages = list(pool.map(lambda it, where: staff_page(it.name, where, read), people, urls))
    for person, page in zip(people, pages):
        person.page = page
    return urls, read


def searches(it: Person | Institution, project: str) -> list[str]:
    if isinstance(it, Institution):
        return [f"{it.name} Kontakt Impressum"]
    name = untitled(it.name)
    where = f"{name} {it.institution or project}"
    return [where, f"{where} E-Mail", f"{name} LinkedIn"]
