import logging

from pydantic import ValidationError

from report_generator.context.schemas import Context
from report_generator.evidence.service import separate_pages
from report_generator.llm import service as llm
from report_generator.llm import web
from report_generator.llm.utils import results_text
from report_generator.report.schemas import Report
from report_generator.sections.phase_05_business_models import prompts
from report_generator.sections.phase_05_business_models.schemas import Asset, BusinessModels, Model, Models, Supports
from report_generator.sections.phase_05_business_models.utils import (
    CRITERIA,
    cited,
    grounded,
    results,
    scored,
    supported,
    tempered,
)
from report_generator.sections.utils import fit, glossary

log = logging.getLogger(__name__)

MAX_SEARCHES = 30
WORDS = {"name": 5, "product": 20, "solution": 20, "meaning": 20, "payer": 6, "revenue": 6, "example_offer": 12}


def build(context: Context, report: Report) -> BusinessModels:
    """The core asset from the documents, then the business models scored with sourced reasons from the web."""
    overview, introduction, documents = report.overview, report.introduction, separate_pages(context.documents)
    outputs = "\n".join(f"- {output.kind}: {item.name}" for output in introduction.outputs for item in output.items)
    task = prompts.ASSET_TASK.format(
        title=overview.title,
        subtitle=overview.subtitle,
        steps="\n".join(f"{n}. {step.title}: {step.text}" for n, step in enumerate(introduction.steps, 1)),
        outputs=outputs or "none",
        documents=documents,
    )
    messages = [{"role": "user", "content": task}]
    answer = llm.complete(messages, Asset)
    asset = grounded(answer, documents)
    if asset is None:
        messages += [
            {"role": "assistant", "content": answer.model_dump_json()},
            {"role": "user", "content": prompts.ASSET_AGAIN.format(quote=answer.quote)},
        ]
        asset = grounded(llm.complete(messages, Asset), documents)
    if asset is None:
        return BusinessModels()
    task = prompts.MODELS_TASK.format(
        title=overview.title,
        subtitle=overview.subtitle,
        asset=f"{asset.name} (access: {asset.access}): {asset.product} {asset.solution}",
        problem=introduction.logic.problem,
        approach=introduction.logic.approach,
        goal=introduction.logic.goal,
        status=introduction.status,
        team="; ".join(f"{it.name} ({it.role})" for it in overview.institutions) or "unknown",
        beneficiaries="; ".join(f"{it.group}: {', '.join(it.benefits)}" for it in introduction.beneficiaries)
        or "unknown",
    )
    found, seen = web.research(task, Models, MAX_SEARCHES)
    own = [overview.title, *(institution.name for institution in overview.institutions)]
    models = scored(found.models, len(found.categories), results_text(seen).casefold(), own)
    review(models, seen, overview.title)
    tempered(models)
    section = BusinessModels(asset=asset, categories=found.categories, models=models, glossary=found.glossary)
    return tidy(section, overview.title)


def review(models: list[Model], seen: dict[str, dict], title: str) -> None:
    """Keeps the sources whose result states their reason; all if the review fails."""
    keyed = cited(models)
    if not keyed:
        return
    task = prompts.SOURCES_TASK.format(
        title=title,
        reasons="\n".join(
            f"{key}. {reason.why} (Option: {model.meaning} Payer: {model.payer}) Source: {source.url}"
            for key, (model, reason, source) in keyed.items()
        ),
        results=results(seen, [source.url for _, _, source in keyed.values()]),
    )
    try:
        items = llm.complete([{"role": "user", "content": task}], Supports).items
    except (*llm.FAILED, ValidationError) as error:
        log.warning("business models: sources not checked against their results (%r)", error)
        return
    supported(keyed, items, seen)


def tidy(section: BusinessModels, title: str) -> BusinessModels:
    """Fits the texts to their word limits and explains their terms."""
    items = [section.asset, *section.models]
    reasons = [getattr(model, name) for model in section.models for name in CRITERIA]
    fit(
        [
            *[(it, name, words) for it in items for name, words in WORDS.items() if getattr(it, name, None)],
            *[(category, "name", 3) for category in section.categories],
            *[(reason, "why", 20) for reason in reasons],
            *[(source, "name", 5) for reason in reasons for source in reason.sources],
        ]
    )
    used = " ".join(
        [
            *(getattr(it, name, None) or "" for it in items for name in WORDS),
            *(it.name for it in section.categories),
            *(reason.why for reason in reasons),
        ]
    )
    named = " ".join(source.name for reason in reasons for source in reason.sources)
    section.glossary = glossary(section.glossary, used, f"{title} {named}")
    fit([(entry, "explanation", 12) for entry in section.glossary])
    return section
