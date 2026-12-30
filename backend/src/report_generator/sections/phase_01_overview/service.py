import functools
import logging
import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from pydantic import ValidationError

from report_generator.context.schemas import Context
from report_generator.llm import service as llm
from report_generator.llm import web
from report_generator.llm.utils import results_text
from report_generator.report.schemas import Report
from report_generator.sections.phase_00_profile.schemas import Profile
from report_generator.sections.phase_01_overview import prompts
from report_generator.sections.phase_01_overview.schemas import (
    Contact,
    Institution,
    Kpi,
    Overview,
    Participants,
    Partners,
    Person,
    Rejected,
    Team,
)
from report_generator.sections.phase_01_overview.utils import (
    RANGE,
    abbreviated,
    card_email,
    checked,
    corrected,
    domain_of,
    encoded,
    full_name,
    home_of,
    hosting,
    institution_by_email,
    institutional,
    job,
    known_institutions,
    known_people,
    mentions,
    official,
    on_site,
    passages,
    period_of,
    person_page,
    plain_text,
    related,
    shown,
    spelled_as,
    staff_page,
    stands_on,
    total,
    uncited,
    verified_email,
    works_at,
    works_there,
)
from report_generator.sections.service import fit
from report_generator.sections.utils import (
    in_parallel,
    own_documents,
    separate_pages,
    sheet,
    untitled,
    within_budget,
    words,
)

log = logging.getLogger(__name__)

TOPIC = (
    "team lead researcher professor partner institution university institute company funding period contact email "
    "Team Leitung Mitarbeiter Professor Partner Hochschule Universität Institut Unternehmen Förderung Laufzeit Kontakt"
)

MAX_KPIS_FROM_MODEL = 2
MAX_LEADS, MAX_RESEARCHERS = 8, 14
DISCOVERY_SEARCHES, PARTNER_SEARCHES, RESULTS_PER_SEARCH = 12, 8, 8
STAFF_SEARCHES, SEARCHES_PER_INSTITUTION, MAX_STAFF_SEARCHES = 4, 2, 20
CONTACT_RESULTS, SEARCHES_PER_CONTACT, PARALLEL_CHECKS, STAFF_PAGE_RESULTS = 5, 2, 8, 5


def build(context: Context, report: Report) -> Overview:
    """Builds page 1 from sourced names, figures and links."""
    profile = report.profile
    material, facts = separate_pages(context.documents), sheet(profile)
    documents = material
    stored = context.project_page if profile.website and profile.website == context.project_url else None
    page = stored or (web.extract(profile.website) if profile.website else "")
    project = next((fact.value for fact in profile.facts if fact.topic == "name"), context.title)
    mine = own_documents(context, profile)
    budgeted = within_budget(mine, TOPIC)
    read = prompts.OVERVIEW_TASK.format(profile=facts, page=page or "none", documents=budgeted)
    search = prompts.PARTICIPANTS_TASK.format(
        project=project, profile=facts, url=profile.website or "none", page=page or "none"
    )
    with ThreadPoolExecutor(2) as pool:
        reading = pool.submit(llm.complete, [{"role": "user", "content": read}], Overview)
        listing = pool.submit(authors, project, budgeted)
        found, seen = web.research(search, Participants, DISCOVERY_SEARCHES, RESULTS_PER_SEARCH)
        overview, team = reading.result(), listing.result()
    overview.title = spelled_as(overview.title, material)
    quotes = "\n".join(fact.quote for fact in profile.facts)
    # fact quotes may come from the web
    own = (uncited(separate_pages(mine)) + page).casefold()
    material += quotes + page + results_text(seen)
    text = material.casefold()
    overview.leads = known_people([*overview.leads, *found.leads], text)[:MAX_LEADS]
    theirs = [Institution(name=it.institution) for it in overview.leads if it.institution]
    host = overview.host if hosting(overview.host, profile.website, page) else None
    if host:
        theirs.append(Institution(name=host))
        material += f"\n{host}"
        text = material.casefold()
    elif overview.host:
        log.info("overview: %s not taken as the project page's institution, the page does not show it", overview.host)
    institutions = [*overview.institutions, *found.institutions, *theirs]
    overview.institutions = known_institutions(institutions, text, overview.leads, own)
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
    material += results_text(also)
    text = material.casefold()
    institutions = known_institutions([*overview.institutions, *partners.institutions], text, overview.leads, own)
    home = home_of(institutions, overview.leads)
    hosts = words(host or "")
    row = next((it for it in institutions if hosts and (hosts <= words(it.name) or words(it.name) <= hosts)), None)
    overview.institutions, overview.partners = shown(institutions, home, row)
    staff, more = colleagues(project, overview, profile.website, page)
    results = web.merged(seen, more, also)
    material += results_text(more)
    text = material.casefold()
    researchers = [*overview.researchers, *team, *found.researchers, *staff]
    everyone = known_people([*overview.leads, *researchers], text)
    places = overview.institutions
    for person in everyone:
        person.institution = abbreviated(person.institution, text, places) or person.institution
    related_ones = [it for it in everyone[len(overview.leads) :] if related(it, own, results, overview.title, places)]
    texts = [separate_pages([it]) for it in mine] + [page]
    texts += [f"{it.get('title', '')} {it['content']}" for it in results.values()]
    related_ones = researching(related_ones, overview.title, texts)
    related_ones.sort(key=lambda it: not (home and works_there(it, home)))
    overview.researchers = related_ones[:MAX_RESEARCHERS]
    for person in [*overview.leads, *overview.researchers]:
        person.name = full_name(person.name, documents) or person.name
        person.position = job(person.position)
        mine = words(person.institution or "")
        person.institution = next((it.name for it in institutions if works_at(mine, it)), None) or person.institution
    stated = [
        *RANGE.findall(page),
        overview.period,
        *(fact.value for fact in profile.facts if fact.topic == "period"),
        *RANGE.findall(material),
    ]
    overview.period = next(filter(None, (period_of(it, material) for it in stated)), None)
    overview.website = profile.website
    funders = [it.name for it in overview.institutions if it.role == "funder"]
    figures = checked(overview.kpis, material)
    stated = [it for it in figures if "€" not in it.value or funded(it, profile, funders, own, results)]
    overview.kpis = stated[:MAX_KPIS_FROM_MODEL]
    contact(overview, material)
    fit(
        [
            (overview, "title", 5),
            (overview, "subtitle", 7),
            *[(it, "position", 5) for it in [*overview.leads, *overview.researchers] if it.position],
        ]
    )
    return overview


def funded(kpi: Kpi, profile: Profile, funders: list[str], own: str, results: dict[str, dict]) -> bool:
    """Whether the project itself or an official page states the sum as the whole project's."""
    link = re.search(r"https?://[^\s\])]+", kpi.source)
    text = own
    if link:
        url = link.group()
        if not official(url, profile.website, funders):
            log.info("overview: dropped KPI %s = %r, %s is no official page", kpi.label, kpi.value, url)
            return False
        quotes = [fact.quote for fact in profile.facts if url in fact.source]
        text = "\n".join([web.extract(url), results.get(url, {}).get("content", ""), *quotes])
    if not total(kpi.value, text):
        log.info("overview: dropped KPI %s = %r, not the total in %s", kpi.label, kpi.value, kpi.source)
        return False
    return True


def authors(project: str, material: str) -> list[Person]:
    """Everyone the documents name; none if the call fails."""
    task = prompts.TEAM_TASK.format(project=project, documents=material)
    team = llm.attempt(task, Team, "overview: no authors from the documents", thinking=False)
    return team.people if team else []


def colleagues(project: str, overview: Overview, url: str | None, page: str) -> tuple[list[Person], dict[str, dict]]:
    """Searches the web for the project's researchers at each institution."""
    places = "\n".join(
        f"- {it.name}" + (f" ({', '.join(it.units)})" if it.units else "") for it in overview.institutions
    )
    task = prompts.STAFF_TASK.format(
        project=project,
        institutions=places or "unknown",
        leads=", ".join(it.name for it in overview.leads) or "unknown",
        url=url or "none",
        page=page or "none",
    )
    searches = min(MAX_STAFF_SEARCHES, STAFF_SEARCHES + SEARCHES_PER_INSTITUTION * len(overview.institutions))
    staff, seen = web.research(task, Team, searches, RESULTS_PER_SEARCH)
    return staff.people, seen


def researching(people: list[Person], project: str, texts: list[str]) -> list[Person]:
    """Keeps the people shown as scientific staff or authors."""
    if not people:
        return []
    listed = "\n\n".join(
        f"{number}. {it.name}, {it.position or 'job unknown'}, {it.institution or 'institution unknown'}\n"
        + "\n".join(f"   - {passage}" for passage in passages(it.name, project, texts))
        for number, it in enumerate(people, 1)
    )
    task = prompts.RESEARCHERS_TASK.format(project=project, people=listed)
    answer = llm.attempt(task, Rejected, "overview: the researchers not checked")
    if answer is None:
        return people
    rejected = set(answer.numbers)
    for number, it in enumerate(people, 1):
        if number in rejected:
            log.info("overview: dropped %s, no researcher by the passage naming them", it.name)
    return [it for number, it in enumerate(people, 1) if number not in rejected]


def contact(overview: Overview, material: str) -> None:
    """Finds a checked contact for each person and institution."""
    people = [*overview.leads, *overview.researchers]
    domain = domain_of(overview.website) if overview.website else None
    where, read = own_pages(people, domain) if domain else ([[] for _ in people], page_html)
    entries = [*(it for it in people if not it.page), *overview.institutions]
    found = in_parallel(lambda it: looked_up(it, overview), entries)
    text = material.casefold()
    for person in people:
        if person.page:
            person.email = verified_email(text, person.email, name=person.name)
    searched: list[Person] = []
    for it, (answer, seen) in zip(entries, found):
        email = shown_email(answer, seen, it.name)
        if isinstance(it, Person):
            if place := corrected(it, answer.institution, seen, overview.institutions):
                log.info("overview: %s works at %s, not %s", it.name, place, it.institution)
                it.institution = place
            documented = verified_email(text, it.email, name=it.name)
            it.email = documented or verified_email(email.casefold() if email else "", email, name=it.name)
            if it.email and not documented:
                searched.append(it)
            it.page = answer.page if answer.page and loads(answer.page, it.name) else None
        else:
            it.page = home_page(it.name, answer.page)
            mine = email if email and it.page and institutional(email, domain_of(it.page)) else None
            it.email = verified_email(text, it.email) or mine
    host = home_of(overview.institutions, overview.leads)
    if host and not host.page and overview.website and on_site(host.name, overview.website):
        host.page = home_page(host.name, web.home(overview.website))
    sites = [it.page for it in overview.institutions if it.page] + ([overview.website] if overview.website else [])
    domains = {domain_of(url) for url in sites} | {
        it.email.rpartition("@")[2].casefold() for it in people if it.email and it not in searched
    }
    for person in searched:
        if not any(institutional(person.email, domain) for domain in domains):
            log.info("overview: dropped email %s of %r, not on a domain of the project", person.email, person.name)
            person.email = None
    for person, urls in zip(people, where):
        if person.page or person.email:
            continue
        lists_of = [url for url in urls if person_page(url) and mentions(plain_text(read(url)), person.name)]
        person.email = card_email(person.name, [read(url) for url in lists_of])
        person.page = None if person.email else next(iter(lists_of), None)
    for person in people:
        person.institution = institution_by_email(person, overview.institutions) or person.institution


def own_pages(people: list[Person], domain: str) -> tuple[list[list[str]], Callable[[str], str]]:
    """Finds each person's own page on the project's site."""
    with ThreadPoolExecutor(PARALLEL_CHECKS) as pool:
        found = list(pool.map(lambda it: web.searched(untitled(it.name), STAFF_PAGE_RESULTS, (domain,)), people))
        lists = list(dict.fromkeys(hit["url"] for hits in found for hit in hits if person_page(hit["url"])))
        read = functools.cache(page_html)
        urls = [[hit["url"] for hit in hits] + lists for hits in found]
        pages = list(pool.map(lambda it, where: staff_page(it.name, where, read), people, urls))
    for person, page in zip(people, pages):
        person.page = page
    return urls, read


def looked_up(it: Person | Institution, overview: Overview) -> tuple[Contact, dict[str, dict]]:
    """Looks up the contact of one person or institution; none if the call fails."""
    if isinstance(it, Person):
        who = f'"{untitled(it.name)}" ({it.institution or "unknown institution"})'
        places = "; ".join(place.name for place in overview.institutions)
        rules = prompts.PERSON_CONTACT | {"institution": prompts.PERSON_CONTACT["institution"] + places}
    else:
        who, rules = f'the institution "{it.name}"', prompts.INSTITUTION_CONTACT
    task = prompts.CONTACT_TASK.format(who=who, project=overview.title, **rules)
    try:
        return web.research(task, Contact, SEARCHES_PER_CONTACT, CONTACT_RESULTS)
    except (*llm.FAILED, ValidationError) as error:
        log.warning("overview: no contact found for %r (%r)", it.name, error)
        return Contact(), {}


def shown_email(answer: Contact, seen: dict[str, dict], name: str) -> str | None:
    """The model's email if it stands on the page it names."""
    if not (answer.email and answer.source):
        return None
    if stands_on(answer.email, f"{seen.get(answer.source, {}).get('content', '')} {page_html(answer.source)}"):
        return answer.email
    log.info("overview: dropped email %s of %r, not on %s", answer.email, name, answer.source)
    return None


def home_page(name: str, url: str | None) -> str | None:
    """The institution's home page the model found, unless it is dead."""
    if not url:
        return None
    if url.startswith("www."):
        url = f"https://{url}"
    if not url.startswith("http") or web.opened(encoded(url)) is None:
        log.info("overview: dropped page %s of %r, it does not load", url, name)
        return None
    return url


def page_html(url: str) -> str:
    """The page's HTML; empty if it does not load."""
    try:
        return web.fetched(encoded(url)).decode("utf-8", "replace")
    except (OSError, ValueError) as error:
        log.info("overview: could not read %s (%s)", url, error)
        return ""


def loads(url: str, name: str | None = None) -> bool:
    """Whether the page loads and, if a name is given, names them."""
    body = plain_text(page_html(url))
    if not body:
        return False
    if name and not mentions(body, name):
        log.info("overview: dropped link %s, it does not name %s", url, name)
        return False
    return True
