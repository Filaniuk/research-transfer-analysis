import logging

from report_generator.evidence.service import plain
from report_generator.llm.utils import results_text
from report_generator.sections.phase_05_business_models.schemas import Asset, Link, Model, Rationale, Support
from report_generator.sections.utils import sourced, verbatim

log = logging.getLogger(__name__)

ACCESS = ("open", "protected", "unclear")
CRITERIA = ("relevance", "scalability", "fit", "feasibility", "entry")
TOP = 5


def grounded(asset: Asset, documents: str) -> Asset | None:
    """The core asset if the documents show it; its access stays unclear unless they show that too."""
    text = plain(documents)
    if not verbatim(asset.quote, text):
        log.warning("business models: the documents do not show the core asset %r", asset.name)
        return None
    if asset.access not in ACCESS or asset.access != "unclear" and not verbatim(asset.access_quote, text):
        asset.access = "unclear"
    return asset


def scored(models: list[Model], categories: int, found: str, own: list[str]) -> list[Model]:
    """Models of listed categories, each once, at most 4, in category order; only sources the search showed."""
    kept: dict[int, Model] = {}
    for model in models:
        if model.category not in range(1, categories + 1):
            log.info("business models: dropped a model of unknown category %r", model.category)
            continue
        for name in CRITERIA:
            rationale = getattr(model, name)
            rationale.score = min(max(rationale.score, 1), TOP)
            rationale.sources = [it for it in rationale.sources if sourced(it.name, it.url, found, own)][:3]
        kept.setdefault(model.category, model)
    return sorted(kept.values(), key=lambda model: model.category)[:4]


def tempered(models: list[Model]) -> None:
    """A top score without a source drops by one."""
    for model in models:
        for name in CRITERIA:
            if (rationale := getattr(model, name)).score == TOP and not rationale.sources:
                rationale.score = TOP - 1
                log.info("business models: %s %r lowered to %d, no source states it", name, rationale.why, TOP - 1)


def cited(models: list[Model]) -> dict[str, tuple[Model, Rationale, Link]]:
    """Each source with its model and reason, keyed S1, S2, …"""
    reasons = [(model, getattr(model, name)) for model in models for name in CRITERIA]
    return {f"S{n}": it for n, it in enumerate([(m, r, s) for m, r in reasons for s in r.sources], 1)}


def results(seen: dict[str, dict], urls: list[str]) -> str:
    """The search results of these urls as text."""
    return results_text({url: seen[url] for url in dict.fromkeys(urls) if url in seen})


def supported(keyed: dict[str, tuple[Model, Rationale, Link]], items: list[Support], seen: dict[str, dict]) -> None:
    """Keeps a source only if the review quotes it from its result."""
    quotes = {it.key.strip().upper(): it.quote for it in items}
    for key, (_, reason, source) in keyed.items():
        if not verbatim(quotes.get(key, ""), plain(results(seen, [source.url]))):
            reason.sources.remove(source)
            log.info("business models: dropped source %r, its result does not state %r", source.name, reason.why)
