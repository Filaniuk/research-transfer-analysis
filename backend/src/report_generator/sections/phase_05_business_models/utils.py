import logging

from report_generator.evidence.service import plain
from report_generator.sections.phase_05_business_models.schemas import Asset, Model
from report_generator.sections.utils import sourced, verbatim

log = logging.getLogger(__name__)

ACCESS = ("open", "protected", "unclear")
CRITERIA = ("relevance", "scalability", "fit", "feasibility", "entry")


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
            rationale.score = min(max(rationale.score, 1), 3)
            rationale.sources = [it for it in rationale.sources if sourced(it.name, it.url, found, own)][:3]
        kept.setdefault(model.category, model)
    return sorted(kept.values(), key=lambda model: model.category)[:4]
