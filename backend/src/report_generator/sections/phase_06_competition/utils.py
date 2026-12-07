import logging
import re
from pathlib import Path
from urllib.parse import urlsplit

from report_generator.llm.utils import host, results_text, shown
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections.phase_06_competition.schemas import (
    Candidate,
    Check,
    Competitor,
    Feature,
    Finding,
    Offered,
    Profile,
)
from report_generator.sections.utils import EUROPE, Source, continued, plain, separate_pages

log = logging.getLogger(__name__)

MAX_COMPETITORS = 12
MIN_QUOTE_WORDS = 3
MIN_TICKS = 2
CORE_FEATURES = 5
MAX_MARKET_FEATURES = 4
MIN_MARKET_FEATURES = 3
MAX_PAGES = 12
MAX_LISTED = 200
FILE = re.compile(r"\.(?:jpe?g|png|gif|svg|webp|mp4|mov|zip|pdf|docx?|xlsx?|pptx?)$", re.IGNORECASE)
ASIDE = re.compile(
    r"/(?:blogs?|posts?|news|press|media|insights?|resources?|articles?|stories|customers?|webinars?|events?|podcasts?"
    r"|whitepapers?|glossary|glossar|lexikon|wiki|faqs?|faq-items?|careers?|jobs?|privacy|imprint|impressum|legal"
    r"|wissen[^/]*|ratgeber[^/]*|knowledge[^/]*|academy"
    r"|terms|cookies?|tags?|category|author"
    r"|[^/]*case-stud[^/]*|[^/]*(?:\d+-(?:best|top)|(?:best|top)-\d+)[^/]*)(?:/|$)",
    re.IGNORECASE,
)
NO_TRANSLATION = re.compile(r"\W*(?:empty|none|null|n/?a|leer|keine)\b", re.IGNORECASE)
PAGE_WORDS = ("product", "produkt", "feature", "funktion", "solution", "loesung", "lösung", "platform", "plattform")
KINDS = ("asset", "market")
REGIONS = ("europe", "us", "other")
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
    for _, it in kept[MAX_MARKET_FEATURES:]:
        log.debug("competition: dropped market feature %r, more than %d", it.name, MAX_MARKET_FEATURES)
    return [
        Feature(name=it.name, meaning=it.meaning, test=it.test, kind="market") for _, it in kept[:MAX_MARKET_FEATURES]
    ]


def numbered(features: list[Feature]) -> str:
    """The features with their numbers, meanings and tests."""
    return "\n".join(
        f"{n}. {feature.name}: {feature.meaning}" + (f" Test: {feature.test}" if feature.test.strip() else "")
        for n, feature in enumerate(features, 1)
    )


def page_source(document: Document, page: Page) -> Source:
    """A document page or web page as the model reads it."""
    text = separate_pages([document.model_copy(update={"pages": [page]})])
    if document.name.startswith("http"):
        return Source(text, url=document.name, body=page.text)
    return Source(text, document=document.name, page=page.number, body=page.text)


def regrouped(features: list[Feature], rows: list[list[Check]]) -> None:
    """Moves core features the project lacks to the market and renumbers."""
    shown = {check.feature for check in rows[0]}
    for number, feature in enumerate(features, 1):
        if feature.kind == "asset" and number not in shown:
            log.debug("competition: feature %r moved to the market's, the project does not show it", feature.name)
            feature.kind = "market"
    ticked = {check.feature for row in rows for check in row}
    market = [number for number, feature in enumerate(features, 1) if feature.kind == "market"]
    empty = [number for number in reversed(market) if number not in ticked][: max(0, len(market) - MIN_MARKET_FEATURES)]
    for number in empty:
        log.info("competition: dropped feature %r, no row shows it", features[number - 1].name)
    if (left := len(market) - len(empty)) < MIN_MARKET_FEATURES:
        log.warning("competition: only %d market features", left)
    kept = [number for number in range(1, len(features) + 1) if number not in empty]
    order = sorted(kept, key=lambda number: features[number - 1].kind == "market")
    features[:] = [features[number - 1] for number in order]
    renumbered = {old: new for new, old in enumerate(order, 1)}
    for row in rows:
        for check in row:
            check.feature = renumbered[check.feature]
        row.sort(key=lambda check: check.feature)


def picked(candidates: list[Candidate], seen: dict[str, dict], own: list[str]) -> list[Competitor]:
    """Each competitor once, those not found by the search marked unverified."""
    found = results_text(seen).casefold()
    kept: dict[str, Competitor] = {}
    for it in candidates:
        if not it.name.strip() or any(name and name.casefold() in it.name.casefold() for name in own):
            log.info("competition: dropped competitor %r, one of the project's own", it.name)
            continue
        competitor = placed(Competitor(**it.model_dump(), unverified=not shown(it.url, found)))
        if competitor.unverified:
            log.debug("competition: competitor %r is not in the search, its profile research checks it", it.name)
        kept.setdefault(it.name.casefold(), competitor)
    for it in list(kept.values())[MAX_COMPETITORS:]:
        log.debug("competition: dropped competitor %r, more than %d", it.name, MAX_COMPETITORS)
    return list(kept.values())[:MAX_COMPETITORS]


def comparable(competitor: Competitor) -> bool:
    """Whether the competitor is in business and has an offer."""
    if competitor.closed:
        log.info("competition: dropped competitor %r, a result says it closed: %r", competitor.name, competitor.closed)
        return False
    if not competitor.offer.strip():
        log.warning("competition: dropped competitor %r, its research found no offer to describe", competitor.name)
        return False
    return True


def displayed(competitors: list[Competitor], limit: int) -> list[Competitor]:
    """The competitors with the most ticks, by region."""
    kept = sorted((it for it in competitors if comparable(it)), key=lambda it: -len(it.checks))
    for it in kept[limit:]:
        log.info("competition: left out competitor %r (%d ticks), more than %d to show", it.name, len(it.checks), limit)
    return sorted(kept[:limit], key=lambda it: REGIONS.index(it.region))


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


def joined(batch: list[Source]) -> str:
    return "\n\n".join(f"[{source.url}]\n{source.text}" for source in batch)


def placed(competitor: Competitor) -> Competitor:
    """Sets region and flag from the country code."""
    code = competitor.country.strip().upper()
    competitor.country = code if re.fullmatch(r"[A-Z]{2}", code) else ""
    competitor.region = "europe" if competitor.country in EUROPE else "us" if competitor.country == "US" else "other"
    competitor.flag = code.lower() if competitor.country and (FLAGS / f"{code.lower()}.svg").exists() else ""
    return competitor


def profiled(competitor: Competitor, profile: Profile, text: str) -> None:
    """Fills in the profile from the text."""
    if profile.country.strip():
        competitor.country = profile.country
        placed(competitor)
    competitor.headquarters, competitor.business_model = profile.headquarters, profile.business_model
    competitor.offer, competitor.customers = profile.offer, profile.customers
    if profile.founded and str(profile.founded) in text:
        competitor.founded = profile.founded
    elif profile.founded:
        log.info("competition: dropped founding year %d of %r, not in its results", profile.founded, competitor.name)
    if profile.closed.strip() and plain(profile.closed) in text:
        competitor.closed = profile.closed
    elif profile.closed.strip():
        log.info("competition: dropped closing of %r, not in its results: %r", competitor.name, profile.closed)


def about(competitor: Competitor, seen: dict[str, dict]) -> str:
    """The results that name the competitor or come from its site."""
    site = host(competitor.url)
    texts = [f"{url} {result.get('title', '')} {result['content']}" for url, result in seen.items()]
    return plain(" ".join(text for text in texts if competitor.name.casefold() in text.casefold() or site in text))


def product_page(url: str, competitor: Competitor) -> bool:
    """Whether the URL is a product page of the competitor's site."""
    site, path = host(competitor.url), urlsplit(url).path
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


def located(findings: list[Finding], sources: list[Source], features: int) -> list[Check]:
    """Each finding with the first source that quotes it; the others are dropped."""
    texts = [plain(source.text) for source in sources]
    bodies = [plain(source.body) for source in sources]
    kept = []
    for finding in findings:
        if len(finding.quote.split()) < MIN_QUOTE_WORDS:
            log.info("competition: dropped finding on feature %d, %r is too short", finding.feature, finding.quote)
            continue
        quote = plain(finding.quote)
        source = next((source for source, text in zip(sources, texts) if quote and quote in text), None)
        source = source or next(
            (
                source
                for source, after, body, top in zip(sources, sources[1:], bodies, bodies[1:])
                if (source.url, source.document) == (after.url, after.document) and continued(quote, body, top)
            ),
            None,
        )
        if source is None or not 1 <= finding.feature <= features:
            log.info("competition: dropped finding on feature %d, %r is in no source", finding.feature, finding.quote)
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
