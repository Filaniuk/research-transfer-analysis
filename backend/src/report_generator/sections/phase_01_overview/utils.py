import html
import logging
import re
from collections import Counter, defaultdict
from collections.abc import Callable
from urllib.parse import quote, urljoin, urlsplit

from report_generator.llm.utils import TAG, host
from report_generator.sections.phase_01_overview.schemas import Institution, Kpi, Person
from report_generator.sections.utils import (
    ANCHOR,
    NOTHING,
    PARTICLES,
    REFERENCE,
    ascii_folded,
    name_pattern,
    plain,
    spellings,
    surroundings,
    untitled,
    whole,
    words,
)

log = logging.getLogger(__name__)

ROLES = ("coordinator", "partner", "funder")
DEGREE = re.compile(r",\s*(?:[MB]\.?\s?(?:Sc|Eng|A)\b\.?|Ph\.?\s?D\b\.?|MPH\b)(?:\s*\(\w+\))?")
GENERIC = set(
    "university universität universidad università université hochschule technische technical institute institut "
    "center centre centrum zentrum national research forschung science sciences college school gmbh".split()
)
PERSON_PAGE = re.compile(r"kontakt|contact|phonebook|person|profil|team|mitarbeit|staff|people", re.IGNORECASE)
OWN_PAGE = re.compile(r"detail|profil|/person/|/people/|/staff/|/~", re.IGNORECASE)
MAILTO = re.compile(r"mailto:([^\"'?\s>]+@[^\"'?\s>]+)")
MAX_UNITS, MAX_ROWS, MAX_PASSAGES, MENU_REPEATS = 6, 8, 3, 2
KPI_VALUE = re.compile(
    r"[0-9][0-9.,]*\+?( ?(%|€|EUR|Euro|Mio\.?|Mrd\.?|Tsd\.?|Millionen|Milliarden|millions?|billions?))*", re.IGNORECASE
)
ABOUT = re.compile(r"^(?:ca\.|circa|rund|etwa|about|approx\.?)\s*", re.IGNORECASE)
PERIOD = re.compile(r"\d{2}/\d{4} – \d{2}/\d{4}")
DATE = re.compile(r"(?:\b\d{1,2}\.)?(\d{1,2})[./](\d{4})")
RANGE = re.compile(r"(?:\b\d{1,2}\.)?\d{1,2}[./]\d{4}\s*(?:-|–|bis)\s*(?:\d{1,2}\.)?\d{1,2}[./]\d{4}")
EMAIL = re.compile(r"[^@\s/]+@[^@\s/]+\.[a-z]{2,}", re.IGNORECASE)
PROJECT_ROLE = re.compile(
    r"(?:projekt|project|team)[\s-]?(?:leit\w+|lead\w*|manager\w*|mitglied\w*|member)|vertreter\w*|representative"
    r"|researcher|forscher\w*|wissenschaftler\w*|scientist",
    re.IGNORECASE,
)
PLACEHOLDERS = {"none", "null", "n/a", "keine", "unknown", "-"}
NUMBERS = dict(
    zip("ein eins eine zwei drei vier fünf sechs sieben acht neun zehn elf zwölf".split(), [1, 1, 1, *range(2, 13)])
)
UNIT = re.compile(r"(?:fakultät|faculty|institut für|institute (?:of|for)|department|lehrstuhl|chair)\b", re.IGNORECASE)
NEXT_UNIT = re.compile(rf",\s+(?={UNIT.pattern})", re.IGNORECASE)
WRAPPED = re.compile(r"[^()]+\(([A-ZÄÖÜ][^()]*)\)$")
ABBREVIATION = re.compile(r"\(([A-ZÄÖÜ]{2,})\)")
STATE = {"bund", "bundesregierung", "bundesrepublik deutschland"}
PREFIX = re.compile(r"^[A-ZÄÖÜ]{2,}[- ]")
FUNDER = re.compile(r"ministeri|ministry|stiftung|foundation|forschungsgemeinschaft", re.IGNORECASE)
REFERENCES = re.compile(
    r"^(?:references|bibliography|literatur(?:verzeichnis)?|quellen(?:verzeichnis)?)\s*$.*?(?=^# Document: |\Z)",
    re.IGNORECASE | re.MULTILINE | re.DOTALL,
)
CONTACT = re.compile(r"\b(?:presse|press ?)?(?:kontakt|contact)\b\W{0,3}:[^\n]{0,40}", re.IGNORECASE)
ROLE_UNIT = re.compile(r"koordin|coordinat|projektträger|förder|funding|programm", re.IGNORECASE)
EU_FUNDED = re.compile(r"horizon europe|horizon 2020|drittmittelart:?\s*eu\b", re.IGNORECASE)
MILLIONS = re.compile(r"(\d{1,3}(?:([.,])\d{3})(?:\2\d{3})+)((?: .*)?)$")
UNITS = r"(?:\s?(?:mio|mrd|millionen|milliarden|[mb]illions?)\b\.?)?"
SUM = re.compile(rf"(?:€|\beur)\s?\d[\d.,]*{UNITS}|\d[\d.,]*{UNITS}\s?(?:€|eur\b|euro\b)", re.IGNORECASE)
# '1 642 649' is one number, '2024 100.000' are two
SPACED = re.compile(r"(?<=\d)(?<!\d{4})\s(?=\d{3}\b)")
PUBLIC_SITES = ("europa.eu", "bund.de", "dfg.de")
SHORT = (
    (re.compile(r"\bMillionen\b|\bmillions?\b|\bMio\b\.?", re.IGNORECASE), "Mio."),
    (re.compile(r"\bMilliarden\b|\bbillions?\b|\bMrd\b\.?", re.IGNORECASE), "Mrd."),
    (re.compile(r"\bEuro\b|\bEUR\b", re.IGNORECASE), "€"),
)


def checked(kpis: list[Kpi], material: str) -> list[Kpi]:
    """Keeps sourced figures, each once, written short."""
    kept, folded = [], material.casefold()
    for kpi in kpis:
        label = kpi.label.casefold().split()
        if not label or any(character.isdigit() for character in kpi.label) or label[0] in NUMBERS:
            log.info("overview: dropped KPI %r, its label is a figure", kpi.label)
            continue
        value = suffixed(kpi.value)
        first, _, rest = value.partition(" ")
        if spelled := NUMBERS.get(first.casefold()) if rest else None:
            value, spellings = f"{spelled} {rest}", {f"{first} {rest.split()[0]}".casefold()}
            found = any(it in folded for it in spellings)
        else:
            number = re.match(r"[0-9][0-9.,]*[0-9]|[0-9]", value)
            spellings = {number.group(), number.group().translate(str.maketrans(",.", ".,"))} if number else set()
            found = any(it in material for it in spellings)
        if KPI_VALUE.fullmatch(value) and not DATE.search(value) and found:
            value = shortened(value)
            if any(value.replace(",", ".") == it.value.replace(",", ".") for it in kept):
                log.info("overview: dropped KPI %s = %r, shown already", kpi.label, value)
                continue
            kept.append(kpi.model_copy(update={"value": value}))
        else:
            log.info("overview: dropped KPI %s = %r (source %s)", kpi.label, kpi.value, kpi.source)
    return kept


def suffixed(value: str) -> str:
    """The figure with its currency behind it."""
    value = ABOUT.sub("", value.strip())
    found = re.match(r"(?:€|EUR\b)\s?(.+)", value, re.IGNORECASE)
    return f"{found.group(1).rstrip('.,')} €" if found else value


def shortened(value: str) -> str:
    """The figure with short units, from a million on in millions."""
    for pattern, short in SHORT:
        value = pattern.sub(short, value)
    if grouped := MILLIONS.match(value):
        amount = int(re.sub(r"\D", "", grouped.group(1))) / 1_000_000
        value = f"{amount:g}".replace(".", ",") + " Mio." + grouped.group(3)
    return value


def total(value: str, text: str) -> bool:
    """Whether the text states the sum, and behind the same word no other one, as it does for shares."""
    text = SPACED.sub(".", text)
    sums: dict[str, set[str]] = defaultdict(set)
    for found in SUM.finditer(text):
        before = re.findall(r"[^\W\d_]{5,}", text[max(0, found.start() - 80) : found.start()])
        sums[before[-1].casefold() if before else ""].add(amount(found.group()))
    stated = [figures for figures in sums.values() if amount(value) in figures]
    return bool(stated) and all(len(figures) == 1 for figures in stated)


def amount(figure: str) -> str:
    """The sum in one form, to compare it with others."""
    spaced = re.sub(r"(?<=\d)(?=[^\W\d]|€)", " ", re.sub(r"[.,]00\b", "", figure))
    return shortened(suffixed(spaced)).replace(",", ".").replace(" ", "")


def official(url: str, website: str | None, funders: list[str]) -> bool:
    """Whether the page is the project's own, a funder's or one of the state or the Union."""
    site = host(url)
    public = any(site == it or site.endswith(f".{it}") for it in PUBLIC_SITES)
    return public or site == host(website or "") or any(on_site(name, url) for name in funders)


def named(name: str, text: str) -> bool:
    return bool(words(name)) and all(word in text for word in words(name))


def job(position: str | None) -> str | None:
    """The position, unless it is a title, a placeholder, a link or only a role in the project."""
    said = REFERENCE.sub("", untitled(position or ""))
    return None if NOTHING.fullmatch(said) or PROJECT_ROLE.fullmatch(said) or "://" in said else position


def natural(name: str) -> bool:
    """Whether the text is a person's name, not a sentence."""
    parts = untitled(name).split()
    capitalized = all(part[0].isupper() or part in PARTICLES for part in parts)
    whole = bool(parts) and not parts[-1].endswith(".")
    return 0 < len(parts) <= 5 and capitalized and whole and not any(character.isdigit() for character in name)


def separated(people: list[Person]) -> list[Person]:
    """Splits entries that name several people."""
    kept = []
    for person in people:
        person = person.model_copy(update={"name": DEGREE.sub("", person.name)})
        names = [name.strip() for name in person.name.split(",")]
        if len(names) < 2 or any(len(name.split()) < 2 for name in names):
            kept.append(person)
            continue
        place = None if " / " in (person.institution or "") else person.institution
        kept += [Person(name=name, institution=place, position=person.position) for name in names]
    return kept


def known_people(people: list[Person], text: str) -> list[Person]:
    """Each sourced person once, duplicates merged."""
    kept: list[Person] = []
    folded = ascii_folded(text)
    for person in separated(people):
        surname, comma, given = person.name.partition(",")
        if comma:
            person = person.model_copy(update={"name": f"{given.strip()} {surname.strip()}"})
        if not natural(person.name):
            log.info("overview: dropped %r, not a name", person.name)
            continue
        parts = untitled(person.name).split()
        written = name_pattern(person.name).search(text) or name_pattern(ascii_folded(person.name)).search(folded)
        if len(parts) > 1 and named(parts[-1], text) and not written:
            log.info("overview: %s only with an initial in the sources", person.name)
            parts = [parts[0][0], parts[-1]]
        initials = [f"{part}." if len(part) == 1 and part.isupper() else part for part in parts]
        if initials != untitled(person.name).split():
            person = person.model_copy(update={"name": " ".join(initials)})
        mine = words(ascii_folded(person.name))
        if not named(ascii_folded(person.name), folded):
            log.info("overview: dropped %s, not in the sources", person.name)
        elif same := next(
            (it for it in kept if mine <= (theirs := words(ascii_folded(it.name))) or theirs <= mine), None
        ):
            for field in ("institution", "position", "email"):
                setattr(same, field, getattr(same, field) or getattr(person, field))
            if len(mine) > len(words(ascii_folded(same.name))):
                same.name = person.name
        else:
            kept.append(person)
    return kept


def known_institutions(
    institutions: list[Institution], text: str, leads: list[Person] | None = None, own: str | None = None
) -> list[Institution]:
    """Each sourced institution once, coordinator first, funders last."""
    eu = bool(EU_FUNDED.search(text if own is None else own))
    unique: list[Institution] = []
    for it in institutions:
        inner = WRAPPED.match(it.name)
        if inner and FUNDER.search(inner[1]) and not FUNDER.search(it.name.partition("(")[0]):
            it.name = inner[1]
        head, _, unit = it.name.partition(", ")
        if UNIT.match(unit):
            # else the shorter faculty name wins and the university is lost
            it.name, it.units = head, [unit, *it.units]
        if not named(it.name, text):
            log.info("overview: dropped %s, not in the sources", it.name)
            continue
        if ":" in it.name:
            log.info("overview: dropped %r, a label, not an institution", it.name)
            continue
        it.role = "funder" if FUNDER.search(it.name) else it.role if it.role in ROLES else "partner"
        mine = words(it.name)
        it.units = [
            unit
            for listed in it.units
            for unit in NEXT_UNIT.split(listed.replace("))", ")"))
            if unit.strip().casefold() not in PLACEHOLDERS
            and not unit.startswith("(")
            and named(unit, text)
            and not ROLE_UNIT.search(unit)
            and not words(unit) <= mine
        ]
        first = next((other for other in unique if mine <= words(other.name) or words(other.name) <= mine), None)
        if first is None:
            unique.append(it)
            continue
        first.units += [unit for unit in it.units if unit not in first.units]
        first.role = "coordinator" if "coordinator" in (first.role, it.role) else first.role
        first.name = min(first.name, it.name, key=len)
    for it in unique:
        if it.role == "coordinator" and not coordinates(it.name, text, eu):
            log.info("overview: %s is no coordinator, no source states it", it.name)
            it.role = "partner"
    if not any(it.role == "coordinator" for it in unique):
        if stated := next((it for it in unique if coordinates(it.name, text, eu)), None):
            stated.role = "coordinator"
    host = home_of([it for it in unique if not UNIT.match(it.name)], leads or [])
    if host:
        host.units += [it.name for it in unique if UNIT.match(it.name) and it is not host and it.name not in host.units]
    units = {unit.casefold() for it in unique for unit in it.units}
    unique = [it for it in unique if it.name.casefold() not in units]
    if any("bundesminist" in it.name.casefold() for it in unique):
        unique = [it for it in unique if it.name.casefold() not in STATE]
    for it in unique:
        units = {plain(PREFIX.sub("", unit)): unit for unit in reversed(it.units)}
        it.units = list(units.values())[::-1][:MAX_UNITS]
    return sorted(unique, key=lambda it: ROLES.index(it.role))


def coordinates(name: str, text: str, eu: bool) -> bool:
    """Whether the text names the institution as coordinator."""
    heads = {name, name.partition(" (")[0], name.partition(" - ")[0]}
    words = "koordin|coordinat|projektträger" if eu else "koordin|coordinat"
    for it in (re.escape(head.strip().casefold()) for head in heads if head.strip()):
        before = rf"(?:{words})\w*(?:\s+(?:by|von|durch)(?:\s+(?:the|der|dem))?)?[\s:]*{it}"
        after = rf"{it}\s*\(\w*(?:koordin|coordinat)|{it}\s+(?:koordiniert|coordinates)"
        if re.search(f"{before}|{after}", text):
            return True
    return False


def home_of(institutions: list[Institution], leads: list[Person]) -> Institution | None:
    """The lead's institution, else the coordinator, else the first partner."""
    hosts = [it for it in institutions if it.role != "funder"]
    theirs = [mine for lead in leads if (mine := words(lead.institution or ""))]
    return (
        next((it for mine in theirs for it in hosts if works_at(mine, it) or mine <= words(it.name)), None)
        or next((it for it in hosts if it.role == "coordinator"), None)
        or next(iter(hosts), None)
    )


def works_at(mine: set[str], institution: Institution) -> bool:
    """Whether the words of a person's institution name it or one of its units."""
    places = [words(institution.name), *map(words, institution.units)]
    return bool(mine) and any(place and place <= mine for place in places)


def works_there(person: Person, institution: Institution) -> bool:
    """works_at(), also when their institution is named shorter."""
    mine = words(person.institution or "")
    return works_at(mine, institution) or bool(mine) and mine <= words(institution.name)


def abbreviated(place: str | None, text: str, institutions: list[Institution]) -> str | None:
    """The listed institution whose abbreviation stands in the place, or behind it in the text."""
    if not place:
        return None
    for it in institutions:
        if (letters := ABBREVIATION.search(it.name)) and whole(letters[1], place):
            return it.name
    for part in [place, *place.split(", ")]:
        letters = re.search(rf"{re.escape(part.casefold())}\s*\((\w{{2,}})\)", text)
        if letters and (found := next((it for it in institutions if f"({letters[1]})" in it.name.casefold()), None)):
            return found.name
    return None


def institution_by_email(person: Person, institutions: list[Institution]) -> str | None:
    """The listed institution whose web domain their email is on."""
    if not person.email:
        return None
    domain = domain_of(f"https://{person.email.rpartition('@')[2]}")
    places = [it.name for it in institutions if it.page and domain_of(it.page) == domain]
    return None if person.institution in places else next(iter(places), None)


def corrected(person: Person, place: str | None, seen: dict[str, dict], institutions: list[Institution]) -> str | None:
    """The person's institution as the search results name it."""
    if place == person.institution or all(it.name != place for it in institutions):
        return None
    known = (person.institution or "").casefold()
    texts = [f"{hit.get('title', '')} {hit['content']}".casefold() for hit in seen.values()]
    alone = (text for text in texts if mentions(text, person.name) and not (known and known in text))
    return place if any(place.casefold() in text for text in alone) else None


def hosting(name: str | None, website: str | None, page: str) -> bool:
    """Whether the project page's address or text shows that it is the institution's."""
    return bool(name) and (bool(website) and on_site(name, website) or named(name, page.casefold()))


def shown(
    institutions: list[Institution], home: Institution | None, host: Institution | None = None
) -> tuple[list[Institution], list[str]]:
    """The institutions shown as rows; the rest as names only."""
    first = [it for it in institutions if it is home or it is host or it.role != "partner"]
    others = [it for it in institutions if all(it is not chosen for chosen in first)]
    others.sort(key=lambda it: -len(it.units))
    room = max(0, MAX_ROWS - len(first))
    rows = sorted([*first, *others[:room]], key=lambda it: ROLES.index(it.role))
    return rows, [it.name for it in others[room:]]


def uncited(material: str) -> str:
    """The material without its reference lists."""
    return REFERENCES.sub("", material)


def full_name(name: str, documents: str) -> str | None:
    """The full first name if the documents write it."""
    parts = untitled(name).split()
    if len(parts) < 2 or len(parts[0].rstrip(".")) > 2:
        return None
    surname = "(?:" + "|".join(map(re.escape, spellings(parts[-1]))) + r")(?![^\W\d_])"
    pattern = rf"\b{re.escape(parts[0][0])}[^\W\d_]{{2,}}(?:[ \t]+[^\W\d_]{{2,}})?[ \t]+{surname}"
    # 'Supported by Keshri' is running text, no 'S. Keshri'
    found = (" ".join(it.group().split()) for it in re.finditer(pattern, documents, re.IGNORECASE))
    return next(filter(natural, found), None)


def spelled_as(title: str, documents: str) -> str:
    """The title as the documents write it most often."""
    found = Counter(re.findall(re.escape(title), documents, re.IGNORECASE))
    return found.most_common(1)[0][0] if found else title


def period_of(text: str | None, material: str) -> str | None:
    """The period as 'MM/YYYY – MM/YYYY' if its years are sourced."""
    period = " – ".join(f"{int(month):02}/{year}" for month, year in DATE.findall(text or ""))
    in_material = all(year in material for year in re.findall(r"\d{4}", period))
    return period if PERIOD.fullmatch(period) and in_material else None


def related(person: Person, own: str, results: dict[str, dict], project: str, places: list[Institution]) -> bool:
    """Whether the person takes part in the project."""
    own = CONTACT.sub("", own)
    if named(person.name, own) or name_pattern(person.name).search(own):
        return True
    if not any(works_there(person, it) for it in places):
        log.info("overview: dropped %s, not at a listed institution (%s)", person.name, person.institution)
        return False
    pages = (CONTACT.sub("", f"{hit.get('title', '')} {hit['content']}".casefold()) for hit in results.values())
    if any(project.casefold() in page and stated(person.name, page) for page in pages):
        return True
    log.info("overview: dropped %s, no source ties them to the project", person.name)
    return False


def stated(name: str, page: str) -> bool:
    """Whether the page's text names the person, not only a menu that stands on it several times."""
    page = " ".join(ascii_folded(page).split())
    found = name_pattern(ascii_folded(name)).finditer(page)
    return any(page.count(page[max(0, it.start() - 20) : it.end() + 20]) <= MENU_REPEATS for it in found)


def passages(name: str, project: str, texts: list[str]) -> list[str]:
    """Passages that name the person, project texts first."""
    parts = untitled(name).split()
    given, surname = re.escape(parts[0]), rf"{re.escape(parts[-1])}(?![^\W\d_])"
    pattern = re.compile(rf"\b{given}\b[^\n]{{0,30}}?\b{surname}|\b{re.escape(parts[0][0])}\.\s*{surname}")
    found = [(text, match) for text in texts if (match := pattern.search(text))]
    found.sort(key=lambda it: project.casefold() not in it[0].casefold())
    return [surroundings(text, match.group()) for text, match in found[:MAX_PASSAGES]]


def carries(text: str, name: str) -> bool:
    """Whether the text names it in any spelling."""
    return bool(words(name)) and all(any(it in text for it in spellings(word)) for word in words(name))


def mentions(text: str, name: str) -> bool:
    """Whether the text names the person."""
    parts = untitled(name).split()
    if len(parts) < 2 or len(parts[0].rstrip(".")) > 2:
        return carries(text, " ".join(parts[:1] + parts[-1:]))
    return carries(text, parts[-1]) and bool(name_pattern(name).search(text))


def card_email(name: str, pages: list[str]) -> str | None:
    """The first address after the name in a team list, if it carries the surname."""
    pattern, surname = name_pattern(name), spellings(untitled(name).split()[-1].casefold())
    for page in pages:
        text = html.unescape(page).casefold()
        for match in pattern.finditer(text):
            address = MAILTO.search(text, match.end())
            if address and any(it in address.group(1).split("@")[0] for it in surname):
                return address.group(1)
    return None


def domain_of(url: str) -> str:
    return ".".join((urlsplit(url).hostname or "").split(".")[-2:])


def institutional(email: str, domain: str) -> bool:
    """Whether the email is on the domain or a subdomain."""
    host = email.rpartition("@")[2].casefold()
    return bool(domain) and (host == domain or host.endswith(f".{domain}"))


def person_page(url: str) -> bool:
    return bool(PERSON_PAGE.search(urlsplit(url).path))


def own_page(url: str) -> bool:
    return person_page(url) and bool(OWN_PAGE.search(urlsplit(url).path))


def staff_page(name: str, urls: list[str], read: Callable[[str], str]) -> str | None:
    """The person's own page, or the one linked next to their name."""
    for url in urls:
        body = read(url)
        if not mentions(plain_text(body), name):
            continue
        if own_page(url):
            return url
        previous = 0
        for anchor in ANCHOR.finditer(body):
            link = urljoin(url, html.unescape(anchor.group(1)))
            if not own_page(link):
                continue
            if mentions(plain_text(body[previous : anchor.end()]), name) and mentions(plain_text(read(link)), name):
                return link
            previous = anchor.end()
    return None


def encoded(url: str) -> str:
    return quote(url, safe=":/?#[]@!$&'()*+,;=%~")


def plain_text(page: str) -> str:
    return html.unescape(TAG.sub(" ", page)).casefold()


def initials(name: str) -> str:
    """The initials of a name, small words skipped."""
    return "".join(word[0] for word in re.findall(r"[^\W\d_]+", name) if word[0].isupper()).casefold()


def on_site(name: str, url: str) -> bool:
    """Whether the address is on the institution's own domain."""
    domain = domain_of(url)
    return any(word in domain for word in site_words(name)) or domain.split(".")[0] == initials(name.partition("(")[0])


def site_words(name: str) -> set[str]:
    """Name words the institution's own web address would carry."""
    head = re.split(r"\s(?:für|for|of)\s", name, maxsplit=1)[0]
    brackets = (it.casefold() for group in re.findall(r"\(([^)]*)\)", name) for it in re.split(r"[/,\s]+", group))
    own = (word for word in words(head) if len(word) >= 5 and word not in GENERIC)
    return {it for word in own for it in spellings(word)} | {it for it in brackets if len(it) >= 3}


def stands_on(email: str, page: str) -> bool:
    """Whether the address is written on the page, as text or in a mailto link."""
    return email.casefold() in html.unescape(page).casefold()


def verified_email(text: str, *candidates: str | None, name: str | None = None) -> str | None:
    """The first sourced email; for a person, one with their name."""
    names = {it for word in words(name or "") for it in spellings(word)}
    surname = spellings(untitled(name).split()[-1].casefold()) if name else set()
    for it in filter(None, candidates):
        local, _, domain = it.casefold().partition("@")
        # 'buerkle@buerkle-gmbh.de' is a namesake company's
        namesake = any(re.search(rf"\b{re.escape(word)}\b", domain) for word in surname)
        mine = not name or (any(part in local for part in names) and not namesake)
        if EMAIL.fullmatch(it) and it.casefold() in text and mine:
            return it
    return None
