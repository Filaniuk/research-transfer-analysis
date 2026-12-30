import logging
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

from report_generator.llm import web
from report_generator.llm.utils import host, html_text, results_text, shown
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections.phase_01_overview.schemas import Overview
from report_generator.sections.phase_04_problems.schemas import Problems
from report_generator.sections.phase_06_competition.schemas import (
    Candidate,
    Capability,
    Check,
    Competitor,
    Feature,
    Finding,
    Offered,
    Profile,
)
from report_generator.sections.utils import (
    EUROPE,
    MIN_PART,
    MIN_QUOTE_WORDS,
    Source,
    absolute,
    addressed,
    holder,
    plain,
    separate_pages,
    stems,
    whole,
)

log = logging.getLogger(__name__)

MAX_COMPETITORS = 20
MIN_TICKS = 2
CORE_FEATURES = 5
NEW_FEATURE = 2
MARKET_CANDIDATES = 10
MAX_MARKET_FEATURES = 6
MIN_MARKET_FEATURES = 3
MIN_BACKERS = 2
MAX_PAGES = 12
MAX_LISTED = 200
FILE = re.compile(r"\.(?:jpe?g|png|gif|svg|webp|mp4|mov|zip|pdf|docx?|xlsx?|pptx?)$", re.IGNORECASE)
ASIDE = re.compile(
    r"/(?:blogs?|posts?|news|press|media|insights?|resources?|articles?|stories|customers?|webinars?|events?|podcasts?"
    r"|whitepapers?|glossary|glossar|lexikon|wiki|faqs?|faq-items?|careers?|jobs?|privacy|imprint|impressum|legal"
    r"|wissen[^/]*|ratgeber[^/]*|knowledge[^/]*|academy"
    r"|terms|cookies?|tags?|category|author|issues?|pulls?|commits?|discussions"
    r"|[^/]*case-stud[^/]*|[^/]*(?:\d+-(?:best|top)|(?:best|top)-\d+)[^/]*)(?:/|$)",
    re.IGNORECASE,
)
NO_TRANSLATION = re.compile(r"\W*(?:empty|none|null|n/?a|leer|keine)\b", re.IGNORECASE)
PAGE_WORDS = ("product", "produkt", "feature", "funktion", "solution", "loesung", "lösung", "platform", "plattform")
REPOSITORIES = ("github.com", "gitlab.com")
SHARED_SITES = (
    *REPOSITORIES,
    "zenodo.org",
    "figshare.com",
    "arxiv.org",
    "doi.org",
    "researchgate.net",
    "linkedin.com",
    "wikipedia.org",
    "youtube.com",
    "ncbi.nlm.nih.gov",
    "springer.com",
    "sciencedirect.com",
    "nature.com",
    "mdpi.com",
    "ieee.org",
    "wiley.com",
    "medrxiv.org",
    "biorxiv.org",
)
BEGUN = (
    r"(?:\b(?:since|founded|established|incorporated|created|started|began|releas\w+|launch\w*"
    r"|seit|gegründet|gründung|entstand\w*|fondée?|fondat\w|fundad\w|opgericht)\b|成立|创立|設立)"
)
CITED = re.compile(rf"\((?![^()]*{BEGUN})[^()]*\)|\bet al\.?,?\s*\(?\d{{4}}", re.IGNORECASE)
REAL = re.compile(r"\b(?:real|reale[nmrs]?|echte[nmrs]?|measured|gemessene[nmrs]?)\b", re.IGNORECASE)
SYNTHETIC = re.compile(r"\b(?:synthetic|synthetisch|fictitious|fiktiv)", re.IGNORECASE)
KINDS = ("asset", "market")
ISO = {"UK": "GB", "EL": "GR"}
FLAGS = Path(__file__).parents[2] / "rendering" / "flags"


def arranged(features: list[Feature], limit: int | None = None) -> list[Feature]:
    """At most limit features, each once, the core asset's first."""
    unique: dict[str, Feature] = {}
    for feature in features:
        feature.kind = feature.kind if feature.kind in KINDS else "asset"
        if unique.setdefault(feature.name.casefold(), feature) is not feature:
            log.debug("competition: dropped feature %r, its name is taken", feature.name)
    for feature in list(unique.values())[limit:] if limit is not None else []:
        log.debug("competition: dropped feature %r, more than %d", feature.name, limit)
    return sorted(list(unique.values())[:limit], key=lambda feature: KINDS.index(feature.kind))


def ranked(found: list[Offered], competitors: int) -> list[Feature]:
    """The market features the competitors offer, most common first."""
    counted = [(len({n for n in it.offered_by if 1 <= n <= competitors}), it) for it in found]
    for count, it in counted:
        if not count:
            log.debug("competition: dropped market feature %r, no listed competitor offers it", it.name)
    kept = sorted((pair for pair in counted if pair[0]), key=lambda pair: -pair[0])
    for _, it in kept[MARKET_CANDIDATES:]:
        log.debug("competition: dropped market feature %r, more than %d", it.name, MARKET_CANDIDATES)
    return [
        Feature(name=it.name, meaning=it.meaning, test=it.test, kind="market") for _, it in kept[:MARKET_CANDIDATES]
    ]


def numbered(features: list[Feature]) -> str:
    """The features with their numbers, meanings and tests."""
    return "\n".join(
        f"{n}. {feature.name}: {feature.meaning}" + (f" Test: {feature.test}" if feature.test.strip() else "")
        for n, feature in enumerate(features, 1)
    )


def questions(features: list[Feature], name: str) -> str:
    """One numbered yes-or-no question per feature."""
    return "\n".join(
        f"{n}. Does {name} offer '{feature.name}': {feature.meaning.strip().rstrip('.')}?"
        + (f" Test: {feature.test}" if feature.test.strip() else "")
        for n, feature in enumerate(features, 1)
    )


def widened(core: list[Feature], worded: list[Capability]) -> None:
    """Takes the broader wording of the core features, except what is new."""
    if len(worded) != len(core):
        log.info("competition: core features kept as they were, %d rewordings for %d", len(worded), len(core))
        return
    for number, (feature, it) in enumerate(zip(core, worded), 1):
        if number != NEW_FEATURE and it.meaning.strip():
            log.debug("competition: feature %r widened from %r to %r", feature.name, feature.meaning, it.meaning)
            feature.meaning, feature.test = it.meaning, it.test


def page_source(document: Document, page: Page) -> Source:
    """A document page or web page as the model reads it."""
    text = separate_pages([document.model_copy(update={"pages": [page]})])
    if document.name.startswith("http"):
        return Source(text, url=document.name, body=page.text)
    return Source(text, document=document.name, page=page.number, body=page.text)


def regrouped(features: list[Feature], rows: list[list[Check]]) -> None:
    """Moves core features the project lacks to the market, keeps the most backed market ones and renumbers."""
    shown = {check.feature for check in rows[0]}
    for number, feature in enumerate(features, 1):
        if feature.kind == "asset" and number not in shown:
            log.debug("competition: feature %r moved to the market's, the project does not show it", feature.name)
            feature.kind = "market"
    backers = Counter(check.feature for row in rows[1:] for check in row)
    core = [number for number, feature in enumerate(features, 1) if feature.kind == "asset"]
    ranking = sorted(set(range(1, len(features) + 1)) - set(core), key=lambda number: (-backers[number], number))
    market = [number for number in ranking if backers[number] >= min(MIN_BACKERS, len(rows) - 1)]
    market = market[: CORE_FEATURES + MAX_MARKET_FEATURES - len(core)]
    for number in ranking:
        if number not in market:
            log.info(
                "competition: dropped feature %r, %d competitors show it", features[number - 1].name, backers[number]
            )
    if len(market) < MIN_MARKET_FEATURES:
        log.warning("competition: only %d market features", len(market))
    order = [*core, *market]
    features[:] = [features[number - 1] for number in order]
    renumbered = {old: new for new, old in enumerate(order, 1)}
    for row in rows:
        row[:] = [check for check in row if check.feature in renumbered]
        for check in row:
            check.feature = renumbered[check.feature]
        row.sort(key=lambda check: check.feature)


def makers(overview: Overview) -> list[str]:
    """The institutes and people of the project; whole universities only where no institute is named."""
    partners = [it for it in overview.institutions if it.role != "funder"]
    institutes = [name for it in partners for name in ([f"{unit}, {it.name}" for unit in it.units] or [it.name])]
    people = [*overview.leads, *overview.researchers]
    return [*institutes, *(", ".join(filter(None, (it.name, it.institution))) for it in people)]


def related(competitor: Competitor, profile: Profile, makers: list[str], results: dict[str, dict]) -> bool:
    """Whether a result says that one of the project's own institutes or people makes the offer."""
    quote = profile.maker_quote
    if not 1 <= profile.maker <= len(makers) or len(quote.split()) < MIN_QUOTE_WORDS:
        return False
    if plain(quote) not in plain(results_text(results)):
        log.info("competition: %r stays, the passage on its maker is in no result: %r", competitor.name, quote)
        return False
    log.info("competition: dropped competitor %r, made by %s: %r", competitor.name, makers[profile.maker - 1], quote)
    return True


def parts(name: str) -> set[str]:
    """The maker and the tool of a name such as 'SimTool / FRED'."""
    return {part for it in name.split("/") if (part := plain(it))}


def known(competitor: Competitor, kept: list[Competitor]) -> Competitor | None:
    """The competitor's entry in the list, also under another name or page."""
    twin = next(
        (it for it in kept if parts(it.name) & parts(competitor.name) or same_site(root(it.url), root(competitor.url))),
        None,
    )
    if twin:
        log.debug("competition: %r is the same as %r", competitor.name, twin.name)
    return twin


def closer(competitor: Competitor, twin: Competitor) -> bool:
    """Whether only the competitor, not its twin, links a page named after the tool both name."""
    shared_parts = parts(competitor.name) & parts(twin.name)
    here, there = (plain(root(it.url)) for it in (competitor, twin))
    return any(part in here and part not in there for part in shared_parts)


def front(url: str, own: list[str]) -> str:
    """The home page instead of a file or a page about one of the project's own tools."""
    path = urlsplit(url).path
    aside = FILE.search(path) or any(len(plain(it)) >= MIN_PART and plain(it) in plain(path) for it in own)
    return web.home(url) if aside and not shared(url) else url


def echoes(offer: str, asset: str) -> bool:
    """Whether the offer is the project's own core asset in other words."""
    said = stems(offer)
    return bool(said) and 4 * len(said & stems(asset)) >= 3 * len(said)


def picked(candidates: list[Candidate], seen: dict[str, dict], own: list[str]) -> list[Competitor]:
    """Each competitor once, those not found by the search marked unverified."""
    found = results_text(seen).casefold()
    kept: list[Competitor] = []
    for it in candidates:
        if not it.name.strip() or any(whole(name, it.name) for name in own):
            log.info("competition: dropped competitor %r, one of the project's own", it.name)
            continue
        linked = it.model_dump() | {"url": front(it.url, own)}
        competitor = placed(Competitor(**linked, unverified=not shown(it.url, found)))
        if competitor.unverified:
            log.debug("competition: competitor %r is not in the search, its profile research checks it", it.name)
        if (twin := known(competitor, kept)) is None:
            kept.append(competitor)
        elif closer(competitor, twin):
            kept[kept.index(twin)] = competitor
    for it in kept[MAX_COMPETITORS:]:
        log.debug("competition: dropped competitor %r, more than %d", it.name, MAX_COMPETITORS)
    return kept[:MAX_COMPETITORS]


def comparable(competitor: Competitor) -> bool:
    """Whether the competitor is in business and has an offer."""
    if competitor.closed:
        log.info("competition: dropped competitor %r, a result says it closed: %r", competitor.name, competitor.closed)
        return False
    if competitor.unfinished:
        log.info("competition: dropped competitor %r, not finished yet: %r", competitor.name, competitor.unfinished)
        return False
    if not competitor.offer.strip():
        log.warning("competition: dropped competitor %r, its research found no offer to describe", competitor.name)
        return False
    return True


def displayed(competitors: list[Competitor], limit: int) -> list[Competitor]:
    """The competitors with the most ticks, those with most first."""
    kept = sorted((it for it in competitors if comparable(it)), key=lambda it: -len(it.checks))
    for it in kept[limit:]:
        log.info("competition: left out competitor %r (%d ticks), more than %d to show", it.name, len(it.checks), limit)
    return kept[:limit]


def own_sites(project: list[Check], url: str | None) -> set[str]:
    """The project's own sites, without shared ones."""
    sites = {host(it) for it in [url or "", *(check.url for check in project)] if it}
    return {site for site in sites if not shared(site)}


def shared(url: str) -> bool:
    """Whether the page is on a site many projects share."""
    return any(same_site(host(url), other) for other in SHARED_SITES)


def root(url: str) -> str:
    """The competitor's own part of the web: its site, or its repository or page on a shared one."""
    if not shared(url):
        return host(url)
    path = [part for part in urlsplit(url).path.casefold().split("/") if part]
    return "/".join([host(url), *(path[:2] if host(url) in REPOSITORIES else path)])


def own_repository(competitor: Competitor) -> bool:
    """Whether its link is a repository named after it."""
    return host(competitor.url) in REPOSITORIES and competitor.name.casefold() in competitor.url.casefold()


def own_site(name: str, url: str) -> bool:
    """Whether a site no result shows is surely the competitor's: its address and its home page name it."""
    return addressed(name, url) and not shared(url) and whole(name, html_text(web.opened(url) or ""))


def rehomed(competitor: Competitor, site: str, results: dict[str, dict]) -> None:
    """Links the site its profile names instead, if a result or the site itself shows it is the competitor's."""
    site, named = absolute(site), competitor.name
    if host(site) == host(competitor.url) or own_repository(competitor) and not addressed(named, site):
        return
    found = shown(site, results_text(results).casefold())
    if found or own_site(named, site):
        log.info("competition: %r is read on its own site %s, not on %s", named, site, competitor.url)
        competitor.url, competitor.unverified = site, competitor.unverified and found


def same_site(one: str, other: str) -> bool:
    """Whether two hosts are one site or its subdomain."""
    return one == other or one.endswith(f".{other}") or other.endswith(f".{one}")


def apart(competitors: list[Competitor], sites: set[str]) -> list[Competitor]:
    """Drops competitors and ticks on the project's own sites."""
    kept = []
    for it in competitors:
        if any(same_site(host(it.url), site) for site in sites):
            log.info("competition: dropped competitor %r, %s is a site of the project itself", it.name, host(it.url))
            continue
        quoting = [check for check in it.checks if check.url and any(same_site(host(check.url), s) for s in sites)]
        for check in quoting:
            log.info("competition: dropped a tick of %r, it quotes the project's own site %s", it.name, check.url)
        it.checks = [check for check in it.checks if check not in quoting]
        kept.append(it)
    return kept


def ticked(competitors: list[Competitor]) -> list[Competitor]:
    """The competitors with enough backed features."""
    for it in competitors:
        if len(it.checks) < MIN_TICKS:
            log.info(
                "competition: dropped competitor %r, only %d features of the table backed", it.name, len(it.checks)
            )
    return [it for it in competitors if len(it.checks) >= MIN_TICKS]


def written(names: list[str], documents: str) -> list[str]:
    """The names the documents write, each once, in their first spelling."""
    text, kept = plain(documents), {}
    for name in names:
        if plain(name) and plain(name) in text:
            kept.setdefault(plain(name), name.strip())
        else:
            log.info("competition: dropped named competitor %r, not in the documents", name)
    return list(kept.values())


def distinct_logos(competitors: list[Competitor]) -> None:
    """Clears a logo that several competitors share."""
    logos = [it.logo for it in competitors]
    for it in competitors:
        if it.logo and logos.count(it.logo) > 1:
            log.info("competition: dropped the logo of %r, other competitors got the same", it.name)
            it.logo = ""


def confirmed(competitor: Competitor, results: dict[str, dict]) -> bool:
    """Whether a search found the competitor or its site."""
    found = not competitor.unverified or shown(competitor.url, results_text(results).casefold())
    if not found:
        log.info("competition: dropped competitor %r, no search result shows its site", competitor.name)
    return found


def unsolved(problems: Problems | None) -> str:
    """The problems the project has not solved yet, as prompt text."""
    left = [it for it in (problems.problems if problems else []) if it.status == "open"]
    return "\n".join(f"- {it.title}: {it.impact}" for it in left) or "nothing known"


def joined(batch: list[Source]) -> str:
    """The sources as one text, each under its address."""
    return "\n\n".join(f"[{source.url}]\n{source.text}" for source in batch)


def placed(competitor: Competitor) -> Competitor:
    """Sets region and flag from the country code."""
    code = competitor.country.strip().upper()
    code = ISO.get(code, code)
    competitor.country = code if re.fullmatch(r"[A-Z]{2}", code) else ""
    competitor.region = "europe" if competitor.country in EUROPE else "us" if competitor.country == "US" else "other"
    competitor.flag = code.lower() if competitor.country and (FLAGS / f"{code.lower()}.svg").exists() else ""
    return competitor


def at_home(competitor: Competitor) -> bool:
    """Whether the address of its site ends with its country."""
    ending = host(competitor.url).rpartition(".")[2].upper()
    return competitor.country == ("US" if ending == "EDU" else ISO.get(ending, ending))


def profiled(competitor: Competitor, profile: Profile, text: str) -> None:
    """Fills in the profile from the text."""
    if profile.country.strip():
        competitor.country = profile.country
        placed(competitor)
    competitor.headquarters, competitor.business_model = profile.headquarters, profile.business_model
    competitor.offer, competitor.customers = profile.offer, profile.customers
    seat = plain(profile.country_quote)
    placeless = not (seat and seat in text) and not at_home(competitor)
    if placeless and (competitor.country or competitor.headquarters):
        log.info("competition: %r has no country, %r shows none", competitor.name, profile.country_quote)
        competitor.country = competitor.headquarters = ""
        placed(competitor)
    stated = plain(profile.founded_quote)
    left = CITED.sub(" ", profile.founded_quote)
    dated = str(profile.founded) in left and re.search(BEGUN, left, re.IGNORECASE)
    if profile.founded and dated and stated in text:
        competitor.founded = profile.founded
    elif profile.founded:
        log.info(
            "competition: dropped founding year %d of %r, not stated by %r",
            profile.founded,
            competitor.name,
            profile.founded_quote,
        )
    if len(profile.closed.split()) >= MIN_QUOTE_WORDS and plain(profile.closed) in text:
        competitor.closed = profile.closed
    elif profile.closed.strip():
        log.info("competition: dropped closing of %r, not in its results: %r", competitor.name, profile.closed)


def about(competitor: Competitor, seen: dict[str, dict]) -> str:
    """The results that name the competitor or come from its site."""
    site = root(competitor.url)
    texts = [f"{url} {result.get('title', '')} {result['content']}" for url, result in seen.items()]
    marks = (competitor.name.casefold(), site)
    return plain(" ".join(text for text in texts if any(mark in text.casefold() for mark in marks)))


def product_page(url: str, competitor: Competitor) -> bool:
    """Whether the URL is a product page of the competitor's site."""
    site, path = host(competitor.url), urlsplit(url).path
    if shared(competitor.url) and root(url) != root(competitor.url):
        return False
    if host(url) != site and not host(url).endswith(f".{site}"):
        return False
    subdomain = host(url).removesuffix(site).rstrip(".")
    return not FILE.search(path) and not ASIDE.search(f"/{subdomain.replace('.', '/')}{path}")


def readable(urls: list[str], competitor: Competitor) -> list[str]:
    """The product pages among the URLs, top-level pages first."""
    pages = [url for url in dict.fromkeys(urls) if product_page(url, competitor)]
    return sorted(pages, key=lambda url: (urlsplit(url).path.rstrip("/").count("/"), len(url)))[:MAX_LISTED]


def own_pages(competitor: Competitor, seen: dict[str, dict]) -> list[str]:
    """The competitor's pages, product and feature pages first."""
    found = [url for url in seen if product_page(url, competitor)]
    found.sort(key=lambda url: not any(word in url.casefold() for word in PAGE_WORDS))
    return list(dict.fromkeys([competitor.url, *found]))[:MAX_PAGES]


def invented(finding: Finding, feature: Feature) -> bool:
    """Whether the quote speaks of synthetic data only where the feature asks for real data."""
    quote = f"{finding.quote} {finding.translation}"
    asked = REAL.search(f"{feature.meaning} {feature.test}")
    return bool(asked and SYNTHETIC.search(quote) and not REAL.search(quote))


def located(findings: list[Finding], sources: list[Source], features: list[Feature]) -> list[Check]:
    """Each finding with the first source that quotes it; the others are dropped."""
    texts = [plain(source.text) for source in sources]
    bodies = [plain(source.body) for source in sources]
    kept = []
    for finding in (it for it in findings if it.offered):
        if len(finding.quote.split()) < MIN_QUOTE_WORDS:
            log.info("competition: dropped finding on feature %d, %r is too short", finding.feature, finding.quote)
            continue
        source = holder(plain(finding.quote), sources, texts, bodies)
        if source is None or not 1 <= finding.feature <= len(features):
            log.info("competition: dropped finding on feature %d, %r is in no source", finding.feature, finding.quote)
            continue
        if invented(finding, features[finding.feature - 1]):
            log.info("competition: dropped finding on feature %d, %r is no real data", finding.feature, finding.quote)
            continue
        kept.append(
            Check(
                feature=finding.feature,
                quote=" ".join(finding.quote.split()),
                translation=translated(finding.translation),
                url=source.url,
                document=source.document,
                page=source.page,
            )
        )
    return kept


def translated(translation: str) -> str:
    """The translation if it is a real one-line translation."""
    if "\n" in translation.strip() or NO_TRANSLATION.match(translation):
        return ""
    return " ".join(translation.split())


def settled(checks: list[Check]) -> list[Check]:
    """One check per feature, in feature order."""
    kept: dict[int, Check] = {}
    used: set[str] = set()
    for check in checks:
        if check.feature not in kept and plain(check.quote) not in used:
            kept[check.feature] = check
            used.add(plain(check.quote))
        else:
            log.debug("competition: left out %r for feature %d, shown or quoted already", check.quote, check.feature)
    return [kept[number] for number in sorted(kept)]
