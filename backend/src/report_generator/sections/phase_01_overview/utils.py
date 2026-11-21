import html
import logging
import re
import unicodedata
from collections import Counter
from collections.abc import Callable
from urllib.parse import quote, unquote, urljoin, urlsplit

from report_generator.llm import web
from report_generator.sections.phase_01_overview.schemas import Institution, Kpi, Person

log = logging.getLogger(__name__)

ROLES = ("coordinator", "partner", "funder")
TITLES = {"dr", "prof", "ing", "habil", "dipl", "phd", "msc"}
PARTICLES = {"von", "van", "de", "der", "den", "zu", "da", "di", "del", "la", "le"}
UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})
PERSON_PAGE = re.compile(r"kontakt|contact|phonebook|person|profil|team|mitarbeit|staff|people", re.IGNORECASE)
OWN_PAGE = re.compile(r"detail|profil|/person/|/people/|/staff/|/~", re.IGNORECASE)
ANCHOR = re.compile(r"<a\s[^>]*?href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", re.IGNORECASE | re.DOTALL)
TAG = re.compile(r"<[^>]+>")
MAILTO = re.compile(r"mailto:([^\"'?\s>]+@[^\"'?\s>]+)")
MAX_UNITS, MAX_ROWS = 6, 8
KPI_VALUE = re.compile(
    r"[0-9][0-9.,]*\+?( ?(%|€|EUR|Euro|Mio\.?|Mrd\.?|Tsd\.?|Millionen|Milliarden|millions?|billions?))*", re.IGNORECASE
)
ABOUT = re.compile(r"^(?:ca\.|circa|rund|etwa|about|approx\.?)\s*", re.IGNORECASE)
PERIOD = re.compile(r"\d{2}/\d{4} – \d{2}/\d{4}")
DATE = re.compile(r"(?:\b\d{1,2}\.)?(\d{1,2})[./](\d{4})")
RANGE = re.compile(r"(?:\b\d{1,2}\.)?\d{1,2}[./]\d{4}\s*(?:-|–|bis)\s*(?:\d{1,2}\.)?\d{1,2}[./]\d{4}")
EMAIL = re.compile(r"[^@\s/]+@[^@\s/]+\.[a-z]{2,}", re.IGNORECASE)
EMAIL_IN_TEXT = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}", re.IGNORECASE)
PLACEHOLDERS = {"none", "null", "n/a", "keine", "unknown", "-"}
NUMBERS = dict(
    zip("ein eins eine zwei drei vier fünf sechs sieben acht neun zehn elf zwölf".split(), [1, 1, 1, *range(2, 13)])
)
UNIT = re.compile(r"(fakultät|faculty|institut für|institute (of|for)|department|lehrstuhl|chair)\b", re.IGNORECASE)
FUNDER = re.compile(r"ministeri|ministry|stiftung|foundation|forschungsgemeinschaft", re.IGNORECASE)
REFERENCES = re.compile(
    r"^(?:references|bibliography|literatur(?:verzeichnis)?|quellen(?:verzeichnis)?)\s*$.*?(?=^# Document: |\Z)",
    re.IGNORECASE | re.MULTILINE | re.DOTALL,
)
CONTACT = re.compile(r"\b(?:presse|press ?)?(?:kontakt|contact)\b\W{0,3}:[^\n]{0,40}", re.IGNORECASE)
ROLE_UNIT = re.compile(r"koordin|coordinat|projektträger|förder|funding|programm", re.IGNORECASE)
MILLIONS = re.compile(r"(\d{1,3}(?:([.,])\d{3})(?:\2\d{3})+)((?: .*)?)$")
SHORT = (
    (re.compile(r"\bMillionen\b|\bmillions?\b|\bMio\b\.?", re.IGNORECASE), "Mio."),
    (re.compile(r"\bMilliarden\b|\bbillions?\b|\bMrd\b\.?", re.IGNORECASE), "Mrd."),
    (re.compile(r"\bEuro\b|\bEUR\b", re.IGNORECASE), "€"),
)


def checked(kpis: list[Kpi], material: str) -> list[Kpi]:
    """Sourced numbers, no dates, each once, written short ('2 Mio. €')."""
    kept, folded = [], material.casefold()
    for kpi in kpis:
        label = kpi.label.casefold().split()
        if not label or any(character.isdigit() for character in kpi.label) or label[0] in NUMBERS:
            log.info("overview: dropped KPI %r, its label is a figure", kpi.label)
            continue
        value = ABOUT.sub("", kpi.value.strip())
        if value.startswith("€"):
            value = f"{value[1:].strip()} €"
        first, _, rest = value.partition(" ")
        if spelled := NUMBERS.get(first.casefold()) if rest else None:
            value, spellings = f"{spelled} {rest}", {f"{first} {rest.split()[0]}".casefold()}
            found = any(it in folded for it in spellings)
        else:
            number = re.match(r"[0-9][0-9.,]*[0-9]|[0-9]", value)
            spellings = {number.group(), number.group().translate(str.maketrans(",.", ".,"))} if number else set()
            found = any(it in material for it in spellings)
        if KPI_VALUE.fullmatch(value) and not DATE.search(value) and found:
            for pattern, short in SHORT:
                value = pattern.sub(short, value)
            if grouped := MILLIONS.match(value):
                amount = int(re.sub(r"\D", "", grouped.group(1))) / 1_000_000
                value = f"{amount:g}".replace(".", ",") + " Mio." + grouped.group(3)
            if any(value.replace(",", ".") == it.value.replace(",", ".") for it in kept):
                log.info("overview: dropped KPI %s = %r, shown already", kpi.label, value)
                continue
            kept.append(kpi.model_copy(update={"value": value}))
        else:
            log.info("overview: dropped KPI %s = %r (source %s)", kpi.label, kpi.value, kpi.source)
    return kept


def words(name: str) -> set[str]:
    """Name words without titles and initials."""
    found = re.findall(r"[^\W\d_]{2,}", name)
    return {
        word.casefold() for word in found if word.casefold() not in TITLES and not (len(word) <= 2 and word.isupper())
    }


def named(name: str, text: str) -> bool:
    return bool(words(name)) and all(word in text for word in words(name))


def untitled(name: str) -> str:
    """'Prof. Dr.-Ing. Ada Muster' as 'Ada Muster'."""
    return " ".join(part for part in name.split() if not set(re.findall(r"[^\W\d_]+", part.casefold())) <= TITLES)


def natural(name: str) -> bool:
    """A name, not a sentence: 1–5 capitalized words, no digits, the surname not abbreviated like 'R. Ch.'."""
    parts = untitled(name).split()
    capitalized = all(part[0].isupper() or part in PARTICLES for part in parts)
    whole = bool(parts) and not parts[-1].endswith(".")
    return 0 < len(parts) <= 5 and capitalized and whole and not any(character.isdigit() for character in name)


def known_people(people: list[Person], text: str) -> list[Person]:
    """Each sourced person once, merged, 'Li, P.' as 'P. Li'; invented first names back to initials."""
    kept: list[Person] = []
    folded = ascii_folded(text)
    for person in people:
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
            for field in ("institution", "position", "email", "linkedin"):
                setattr(same, field, getattr(same, field) or getattr(person, field))
            if len(mine) > len(words(ascii_folded(same.name))):
                same.name = person.name
        else:
            kept.append(person)
    return kept


def known_institutions(
    institutions: list[Institution], text: str, leads: list[Person] | None = None
) -> list[Institution]:
    """Each sourced institution once, faculties as units of the leads' one; coordinator first, funders last."""
    unique: list[Institution] = []
    for it in institutions:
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
            for unit in it.units
            if unit.strip().casefold() not in PLACEHOLDERS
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
    if not any(it.role == "coordinator" for it in unique):
        if stated := next((it for it in unique if coordinates(it.name, text)), None):
            stated.role = "coordinator"
    host = home_of([it for it in unique if not UNIT.match(it.name)], leads or [])
    if host:
        host.units += [it.name for it in unique if UNIT.match(it.name) and it is not host and it.name not in host.units]
    units = {unit.casefold() for it in unique for unit in it.units}
    unique = [it for it in unique if it.name.casefold() not in units]
    for it in unique:
        it.units = it.units[:MAX_UNITS]
    return sorted(unique, key=lambda it: ROLES.index(it.role))


def coordinates(name: str, text: str) -> bool:
    """'Projektkoordination: Robert Bosch GmbH', 'coordinated by Robert Bosch GmbH', 'Robert Bosch GmbH (Koordinator)'."""
    it = re.escape(name.casefold())
    pattern = rf"(?:koordin|coordinat)\w*(?:\s+(?:by|von|durch))?[\s:]*{it}|{it}\s*\(\w*(?:koordin|coordinat)"
    return bool(re.search(pattern, text))


def home_of(institutions: list[Institution], leads: list[Person]) -> Institution | None:
    """The first lead's institution, else the coordinator, else the first that does not only fund."""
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


def institution_by_email(person: Person, institutions: list[Institution]) -> str | None:
    """The listed institution on whose web domain their email is, unless their institution is listed as written."""
    if not person.email or any(person.institution == it.name for it in institutions):
        return None
    domain = domain_of(f"https://{person.email.rpartition('@')[2]}")
    return next((it.name for it in institutions if it.page and domain_of(it.page) == domain), None)


def shown(institutions: list[Institution], home: Institution | None) -> tuple[list[Institution], list[str]]:
    """Up to MAX_ROWS rows: the leads' institution, coordinator and funders, then the partners with the most units
    named; further partners as names only."""
    first = [it for it in institutions if it is home or it.role != "partner"]
    others = [it for it in institutions if all(it is not chosen for chosen in first)]
    others.sort(key=lambda it: -len(it.units))
    room = max(0, MAX_ROWS - len(first))
    rows = sorted([*first, *others[:room]], key=lambda it: ROLES.index(it.role))
    return rows, [it.name for it in others[room:]]


def uncited(material: str) -> str:
    """The material without its reference lists."""
    return REFERENCES.sub("", material)


def full_name(name: str, documents: str) -> str | None:
    """'L. Krefft' as 'Lorenz Krefft' if the documents write it."""
    parts = untitled(name).split()
    if len(parts) < 2 or len(parts[0].rstrip(".")) > 2:
        return None
    surname = "(?:" + "|".join(map(re.escape, spellings(parts[-1]))) + r")(?![^\W\d_])"
    pattern = rf"\b{re.escape(parts[0][0])}[^\W\d_]{{2,}}(?:[ \t]+[^\W\d_]{{2,}})?[ \t]+{surname}"
    found = re.search(pattern, documents, re.IGNORECASE)
    return " ".join(found.group().split()) if found else None


def spelled_as(title: str, documents: str) -> str:
    """The title as the documents write it most often."""
    found = Counter(re.findall(re.escape(title), documents, re.IGNORECASE))
    return found.most_common(1)[0][0] if found else title


def period_of(text: str | None, material: str) -> str | None:
    """As '09/2024 – 08/2028', if its years are sourced."""
    period = " – ".join(f"{int(month):02}/{year}" for month, year in DATE.findall(text or ""))
    in_material = all(year in material for year in re.findall(r"\d{4}", period))
    return period if PERIOD.fullmatch(period) and in_material else None


def related(person: Person, own: str, results: dict[str, dict], project: str, home: Institution | None) -> bool:
    """Named in own material, or working at the leads' institution and on a web page together with the project;
    never only as a contact."""
    if named(person.name, CONTACT.sub("", own)):
        return True
    mine = words(person.institution or "")
    if not home or not (works_at(mine, home) or (mine and mine <= words(home.name))):
        log.info("overview: dropped %s, not at the leads' institution (%s)", person.name, person.institution)
        return False
    pages = (CONTACT.sub("", f"{hit.get('title', '')} {hit['content']}".casefold()) for hit in results.values())
    if any(named(person.name, page) and project.casefold() in page for page in pages):
        return True
    log.info("overview: dropped %s, no source ties them to the project", person.name)
    return False


def ascii_folded(text: str) -> str:
    """'André' as 'Andre'."""
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()


def spellings(word: str) -> set[str]:
    """'dürr', 'duerr', 'durr'."""
    return {word, word.translate(UMLAUTS), ascii_folded(word)}


def carries(text: str, name: str) -> bool:
    """named(), in any spelling."""
    return bool(words(name)) and all(any(it in text for it in spellings(word)) for word in words(name))


def profile_of(url: str, name: str) -> bool:
    """Whether the LinkedIn address carries the name; the page itself refuses programs."""
    return carries(unquote(urlsplit(url).path).casefold(), name)


def mentions(text: str, name: str) -> bool:
    """First name and surname; for 'D. Fröhlich' a 'D…' first name next to it."""
    parts = untitled(name).split()
    if len(parts) < 2 or len(parts[0].rstrip(".")) > 2:
        return carries(text, " ".join(parts[:1] + parts[-1:]))
    return carries(text, parts[-1]) and bool(name_pattern(name).search(text))


def name_pattern(name: str) -> re.Pattern:
    """'First Surname' or 'Surname, First'; an initial matches any first name."""
    parts = untitled(name).split()
    # allows 'Krefft1'
    surname = "(?:" + "|".join(map(re.escape, spellings(parts[-1].casefold()))) + r")(?![^\W\d_])"
    if len(parts) < 2:
        return re.compile(rf"\b{surname}")
    given = parts[0].rstrip(".").casefold()
    first = re.escape(given) if len(given) > 2 else re.escape(given[0]) + r"[\w.-]*"
    return re.compile(rf"\b{first}(?:\s+[\w.-]+)?\s+{surname}|\b{surname},\s*{first}")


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


def person_page(url: str) -> bool:
    return bool(PERSON_PAGE.search(urlsplit(url).path))


def own_page(url: str) -> bool:
    return person_page(url) and bool(OWN_PAGE.search(urlsplit(url).path))


def staff_page(name: str, urls: list[str], read: Callable[[str], str]) -> str | None:
    """The person's own page, or the one a page links next to their name."""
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


def page_html(url: str) -> str:
    """Empty if it does not load."""
    try:
        return web.fetched(encoded(url)).decode("utf-8", "replace")
    except (OSError, ValueError) as error:
        log.info("overview: could not read %s (%s)", url, error)
        return ""


def encoded(url: str) -> str:
    return quote(url, safe=":/?#[]@!$&'()*+,;=%~")


def plain_text(page: str) -> str:
    return html.unescape(TAG.sub(" ", page)).casefold()


def loads(url: str, name: str | None = None) -> bool:
    """Loads now and, if a name is given, names them."""
    body = plain_text(page_html(url))
    if not body:
        return False
    if name and not mentions(body, name):
        log.info("overview: dropped link %s, it does not name %s", url, name)
        return False
    return True


def email_in(hits: list[dict], name: str) -> str | None:
    """The first address carrying the person's name."""
    found = (email for hit in hits for email in EMAIL_IN_TEXT.findall(hit["content"]))
    return next((email for email in found if verified_email(email.casefold(), email, name=name)), None)


def linkedin_in(hits: list[dict], name: str) -> str | None:
    """The first LinkedIn profile carrying the person's name."""
    profiles = (hit["url"] for hit in hits if "linkedin.com/in/" in hit["url"])
    return next((unquote(url) for url in profiles if profile_of(url, name)), None)


def site_words(name: str) -> set[str]:
    """Name words its own web address would carry, e.g. 'nemetschek', and 'bmwk' from '(BMWK)'; never the topic after
    'für', since klimaschutz.de is not the 'Bundesministerium für Wirtschaft und Klimaschutz'."""
    head = re.split(r"\s(?:für|for|of)\s", name, maxsplit=1)[0]
    brackets = (it.casefold() for group in re.findall(r"\(([^)]*)\)", name) for it in re.split(r"[/,\s]+", group))
    return {it for word in words(head) if len(word) >= 5 for it in spellings(word)} | {
        it for it in brackets if len(it) >= 3
    }


def website_in(hits: list[dict], name: str) -> str | None:
    """The home page of the first result on its own domain; 'webshop.tu-chemnitz.de' gives 'www.tu-chemnitz.de'."""
    for hit in hits:
        host, domain = urlsplit(hit["url"]).hostname or "", domain_of(hit["url"])
        if any(word in domain for word in site_words(name)):
            site = host if host in (domain, f"www.{domain}") else f"www.{domain}"
            return f"{urlsplit(hit['url']).scheme}://{site}/"
    return None


def domain_email(hits: list[dict], name: str) -> str | None:
    """The first address on its own domain."""
    found = (email for hit in hits for email in EMAIL_IN_TEXT.findall(hit["content"]))
    return next(
        (email for email in found if any(it in email.split("@")[1].casefold() for it in site_words(name))), None
    )


def verified_email(text: str, *candidates: str | None, name: str | None = None) -> str | None:
    """The first sourced address; for a person, one carrying their name, not on a domain named like them."""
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
