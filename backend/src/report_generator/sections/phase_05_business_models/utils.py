import logging
import re

from report_generator.sections.phase_05_business_models.schemas import Asset, Bullet, Category, Model, Revision
from report_generator.sections.utils import plain, quoted, verbatim

log = logging.getLogger(__name__)

ACCESS = ("open", "protected", "unclear")
CRITERIA = ("relevance", "scalability", "fit", "feasibility", "entry")
TOP = 5
MAX_BULLETS = 3
LABEL = re.compile(r"^\s*document:\s*", re.IGNORECASE)
NOT_THE_TIME = r"(?<!\balle )(?<!\bseit )(?<!\bals )(?<!\bthan )(?<!\bunter )(?<!\bunder )(?<!\bevery )"
SEVERAL_YEARS = re.compile(
    NOT_THE_TIME
    + r"\b(?:mehrere\w*|einige\w*|zwei|drei|vier|fünf|several|two|three|four|five|[2-9]) (?:jahren?|years)\b",
    re.IGNORECASE,
)
RARELY = re.compile(r"(?<!nicht )(?<!not )\b(?:selten|rarely|seldom)\b", re.IGNORECASE)
ONE_YEAR = re.compile(NOT_THE_TIME + r"\b(?:ein|einem|eines|one|1) (?:jahr(?:es)?|year)\b", re.IGNORECASE)


def grounded(asset: Asset, documents: str) -> Asset | None:
    """The core asset if the documents show it."""
    text = plain(documents)
    if not verbatim(asset.quote, text):
        log.warning("business models: the documents do not show the core asset %r, quote %r", asset.name, asset.quote)
        return None
    if asset.access not in ACCESS or asset.access != "unclear" and not verbatim(asset.access_quote, text):
        asset.access = "unclear"
    return asset


def labelled(categories: list[Category]) -> None:
    """Removes the full stop from option names."""
    for it in categories:
        it.name = it.name.strip().rstrip(".").strip()


def scored(models: list[Model], categories: int) -> list[Model]:
    """Valid models, each once, at most 4, scores 1 to 5."""
    kept: dict[int, Model] = {}
    for model in models:
        if model.category not in range(1, categories + 1):
            log.info("business models: dropped a model of unknown category %r", model.category)
            continue
        for name in CRITERIA:
            rationale = getattr(model, name)
            rationale.score = min(max(rationale.score, 1), TOP)
        kept.setdefault(model.category, model)
    return sorted(kept.values(), key=lambda model: model.category)[:4]


def backed(bullets: list[Bullet], seen: dict[str, dict], documents: dict[str, str]) -> list[Bullet]:
    """The first bullets whose quote stands in their source."""
    kept: list[Bullet] = []
    for bullet in bullets:
        bullet.source = LABEL.sub("", bullet.source).strip(" []")
        hit = seen.get(bullet.source)
        text = plain(f"{hit.get('title', '')} {hit['content']}") if hit else documents.get(bullet.source, "")
        if not (bullet.text.strip() and quoted(bullet.quote, text)):
            log.info("business models: dropped %r, %s does not state %r", bullet.text, bullet.source, bullet.quote)
        elif bullet not in kept:
            kept.append(bullet)
    return kept[:MAX_BULLETS]


def rated(model: Model) -> str:
    """Each criterion with its score, reason and numbered facts, as prompt text."""
    lines = []
    for name in CRITERIA:
        rationale = getattr(model, name)
        lines.append(f"- {name}: {rationale.score}/5, {rationale.why}")
        lines += [f'  {n}. {it.text} ("{it.quote}")' for n, it in enumerate(rationale.points, 1)]
    return "\n".join(lines)


def revised(model: Model, revision: Revision) -> None:
    """Drops the facts their quotes do not state and corrects each reason a fact contradicts, by one point at most."""
    for name in CRITERIA:
        rationale, new = getattr(model, name), getattr(revision, name)
        why = new.why.strip()
        against = {number for number in new.against if 1 <= number <= len(rationale.points)} - set(new.unproven)
        for number, point in enumerate(rationale.points, 1):
            if number in new.unproven:
                log.info("business models: dropped %r, its quote does not state it: %r", point.text, point.quote)
        rationale.points = [it for number, it in enumerate(rationale.points, 1) if number not in new.unproven]
        if not why or not against:
            continue
        score = min(max(new.score, rationale.score - 1, 1), rationale.score) if new.score else rationale.score
        log.info("business models: %s %d %r is now %d %r", name, rationale.score, rationale.why, score, why)
        rationale.why, rationale.score = why, score


def tempered(models: list[Model]) -> None:
    """A top score without a backed bullet drops by one."""
    for model in models:
        for name in CRITERIA:
            if (rationale := getattr(model, name)).score == TOP and not rationale.points:
                rationale.score = TOP - 1
                log.info("business models: %s %r lowered to %d, no source states it", name, rationale.why, TOP - 1)


def timed(models: list[Model]) -> None:
    """Holds the score for the entry to the time its reason names: 3 for a year, 2 for several."""
    for entry in (model.entry for model in models):
        most = 2 if SEVERAL_YEARS.search(entry.why) else 3 if ONE_YEAR.search(entry.why) else TOP
        if entry.score > most:
            log.info("business models: entry %r lowered from %d to %d", entry.why, entry.score, most)
            entry.score = most


def doubted(models: list[Model]) -> None:
    """Holds the score for the relevance at 3 where its reason says that customers rarely buy it this way."""
    for relevance in (model.relevance for model in models):
        if relevance.score > 3 and RARELY.search(relevance.why):
            log.info("business models: relevance %r lowered from %d to 3", relevance.why, relevance.score)
            relevance.score = 3


def flat(models: list[Model]) -> None:
    """Logs the criteria on which all models score the same."""
    for name in CRITERIA:
        if len(models) > 1 and len({getattr(model, name).score for model in models}) == 1:
            log.warning("business models: all %d models score the same on %s", len(models), name)
