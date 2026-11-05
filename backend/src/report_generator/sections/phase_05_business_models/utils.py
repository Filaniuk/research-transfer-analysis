import logging

from report_generator.evidence.service import plain
from report_generator.llm.utils import shown
from report_generator.sections.phase_05_business_models.schemas import Asset, Link, Model
from report_generator.sections.utils import verbatim

log = logging.getLogger(__name__)

ACCESS = ("open", "protected", "unclear")
WEIGHTS = {"relevance": 2, "scalability": 1, "fit": 1, "feasibility": 1, "entry": 1, "competition": 1}
HIGH, MEDIUM = 16, 12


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
    """Models of listed categories, each once, at most 4, best score first; only sources the search showed."""
    kept: dict[int, Model] = {}
    for model in models:
        if model.category not in range(1, categories + 1):
            log.info("business models: dropped a model of unknown category %r", model.category)
            continue
        for name in WEIGHTS:
            rationale = getattr(model, name)
            rationale.score = min(max(rationale.score, 1), 3)
            rationale.sources = [it for it in rationale.sources if sourced(it, found, own)][:3]
        model.score = sum(weight * getattr(model, name).score for name, weight in WEIGHTS.items())
        model.potential = "high" if model.score >= HIGH else "medium" if model.score >= MEDIUM else "low"
        kept.setdefault(model.category, model)
    ranked = sorted(kept.values(), key=lambda model: -model.score)[:4]
    for model in ranked:
        model.best = model.score == ranked[0].score
    return ranked


def sourced(link: Link, found: str, own: list[str]) -> bool:
    """A named search result that is not the project or one of its partners."""
    own_name = any(name and name.casefold() in link.name.casefold() for name in own)
    return bool(link.name.strip()) and shown(link.url, found) and not own_name
