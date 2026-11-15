import logging
import re
from pathlib import Path
from urllib.parse import urlsplit

from report_generator.evidence.service import plain, separate_pages
from report_generator.llm.utils import host, results_text
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections.phase_06_competition.schemas import (
    Candidate,
    Check,
    Competitor,
    Feature,
    Finding,
    Profile,
    Verdict,
)
from report_generator.sections.utils import Source, continued, sourced, surroundings

log = logging.getLogger(__name__)

MAX_COMPETITORS = 10
MAX_FEATURES = 8
MAX_PAGES = 12
MAX_LISTED = 200
FILE = re.compile(r"\.(?:jpe?g|png|gif|svg|webp|mp4|mov|zip|pdf|docx?|xlsx?|pptx?)$", re.IGNORECASE)
ASIDE = re.compile(
    r"/(?:blogs?|news|press|media|insights?|resources?|articles?|stories|customers?|webinars?|events?|podcasts?"
    r"|whitepapers?|glossary|glossar|lexikon|wiki|faqs?|faq-items?|careers?|jobs?|privacy|imprint|impressum|legal"
    r"|terms|cookies?|tags?|category|author"
    r"|[^/]*case-stud[^/]*|[^/]*(?:\d+-(?:best|top)|(?:best|top)-\d+)[^/]*)(?:/|$)",
    re.IGNORECASE,
)
PAGE_WORDS = ("product", "produkt", "feature", "funktion", "solution", "loesung", "lösung", "platform", "plattform")
KINDS = ("asset", "market")
REGIONS = ("europe", "us", "other")
FLAGS = Path(__file__).parents[2] / "rendering" / "flags"
EUROPE = set(
    "AD AL AT BA BE BG BY CH CY CZ DE DK EE ES FI FR GB GR HR HU IE IS IT LI LT LU LV MC MD ME MK MT NL NO PL PT RO RS"
    " SE SI SK SM UA VA".split()
)


def arranged(features: list[Feature]) -> list[Feature]:
    """At most 8 features, each name once, the core asset's first; an unknown kind counts as the asset's."""
    unique: dict[str, Feature] = {}
    for feature in features:
        feature.kind = feature.kind if feature.kind in KINDS else "asset"
        unique.setdefault(feature.name.casefold(), feature)
    return sorted(list(unique.values())[:MAX_FEATURES], key=lambda feature: KINDS.index(feature.kind))


def numbered(features: list[Feature], only: list[int] | None = None) -> str:
    """The features with their numbers and meanings, all or only the given numbers."""
    listed = enumerate(features, 1)
    return "\n".join(f"{n}. {feature.name}: {feature.meaning}" for n, feature in listed if only is None or n in only)


def page_source(document: Document, page: Page) -> Source:
    """One page of a project document as the model reads it; a web page of the project by its address."""
    text = separate_pages([document.model_copy(update={"pages": [page]})])
    if document.name.startswith("http"):
        return Source(text, url=document.name, body=page.text)
    return Source(text, document=document.name, page=page.number, body=page.text)


def gaps(features: list[Feature], checks: list[Check]) -> list[int]:
    """The numbers of the features without a check."""
    shown = {check.feature for check in checks}
    return [number for number in range(1, len(features) + 1) if number not in shown]


def judged(checks: list[Check], verdicts: list[Verdict]) -> list[Check]:
    """The checks the review upholds as 'offered'."""
    upheld = {verdict.claim for verdict in verdicts if verdict.verdict == "offered"}
    for number, check in enumerate(checks, 1):
        if number not in upheld:
            log.info("competition: feature %d not shown by %r (%s)", check.feature, check.quote, check.url)
    return [check for number, check in enumerate(checks, 1) if number in upheld]


def regrouped(features: list[Feature], rows: list[list[Check]]) -> None:
    """Puts the features the first row, the project's, shows first, as its core, and renumbers every row's checks."""
    shown = {check.feature for check in rows[0]}
    for number, feature in enumerate(features, 1):
        feature.kind = "asset" if number in shown else "market"
    order = sorted(range(1, len(features) + 1), key=lambda number: number not in shown)
    features[:] = [features[number - 1] for number in order]
    renumbered = {old: new for new, old in enumerate(order, 1)}
    for row in rows:
        for check in row:
            check.feature = renumbered[check.feature]
        row.sort(key=lambda check: check.feature)


def picked(candidates: list[Candidate], seen: dict[str, dict], own: list[str]) -> list[Competitor]:
    """Competitors the search showed, each once, at most 10, by region."""
    found = results_text(seen).casefold()
    kept: dict[str, Competitor] = {}
    for it in candidates:
        if not sourced(it.name, it.url, found, own):
            log.info("competition: dropped competitor %r, not shown by the search or the project itself", it.name)
            continue
        kept.setdefault(it.name.casefold(), placed(Competitor(**it.model_dump())))
    return sorted(list(kept.values())[:MAX_COMPETITORS], key=lambda it: REGIONS.index(it.region))


def placed(competitor: Competitor) -> Competitor:
    """Sets region and flag from the country code; no flag for a code without a bundled one."""
    code = competitor.country.strip().upper()
    competitor.country = code if re.fullmatch(r"[A-Z]{2}", code) else ""
    competitor.region = "europe" if competitor.country in EUROPE else "us" if competitor.country == "US" else "other"
    competitor.flag = code.lower() if competitor.country and (FLAGS / f"{code.lower()}.svg").exists() else ""
    return competitor


def profiled(competitor: Competitor, profile: Profile, text: str) -> None:
    """Fills in the profile; the founding year only if the text, through plain(), states it."""
    if profile.country.strip():
        competitor.country = profile.country
        placed(competitor)
    competitor.headquarters, competitor.offer, competitor.customers = (
        profile.headquarters,
        profile.offer,
        profile.customers,
    )
    if profile.founded and str(profile.founded) in text:
        competitor.founded = profile.founded
    elif profile.founded:
        log.info("competition: dropped founding year %d of %r, not in its results", profile.founded, competitor.name)


def about(competitor: Competitor, seen: dict[str, dict]) -> str:
    """The results that name the competitor or come from its site, through plain()."""
    site = host(competitor.url)
    texts = [f"{url} {result.get('title', '')} {result['content']}" for url, result in seen.items()]
    return plain(" ".join(text for text in texts if competitor.name.casefold() in text.casefold() or site in text))


def product_page(url: str, competitor: Competitor) -> bool:
    """A page of the competitor's site or a subdomain that can show its product: no file, blog, news, customer
    story, glossary, job or legal page, be that a folder or a subdomain."""
    site, path = host(competitor.url), urlsplit(url).path
    if host(url) != site and not host(url).endswith(f".{site}"):
        return False
    subdomain = host(url).removesuffix(site).rstrip(".")
    return not FILE.search(path) and not ASIDE.search(f"/{subdomain.replace('.', '/')}{path}")


def readable(urls: list[str], competitor: Competitor) -> list[str]:
    """The product pages among the urls, each once, top-level pages first, at most MAX_LISTED."""
    pages = [url for url in dict.fromkeys(urls) if product_page(url, competitor)]
    return sorted(pages, key=lambda url: (urlsplit(url).path.rstrip("/").count("/"), len(url)))[:MAX_LISTED]


def own_pages(competitor: Competitor, seen: dict[str, dict]) -> list[str]:
    """Its given page, then its product pages the searches found, product and feature pages first."""
    found = [url for url in seen if product_page(url, competitor)]
    found.sort(key=lambda url: not any(word in url.casefold() for word in PAGE_WORDS))
    return list(dict.fromkeys([competitor.url, *found]))[:MAX_PAGES]


def located(findings: list[Finding], sources: list[Source], features: int) -> list[Check]:
    """Each finding with the first source that holds its quote verbatim, on one page or running onto the next page
    of the same document; a finding quoted from no source is dropped."""
    texts = [plain(source.text) for source in sources]
    bodies = [plain(source.body) for source in sources]
    kept = []
    for finding in findings:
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
                url=source.url,
                document=source.document,
                page=source.page,
                context=surroundings(source.text, finding.quote),
            )
        )
    return kept


def settled(checks: list[Check]) -> list[Check]:
    """One check per feature, the first found, in feature order; a quote stands for one feature only."""
    kept: dict[int, Check] = {}
    used: set[str] = set()
    for check in checks:
        if check.feature not in kept and plain(check.quote) not in used:
            kept[check.feature] = check
            used.add(plain(check.quote))
    return [kept[number] for number in sorted(kept)]
