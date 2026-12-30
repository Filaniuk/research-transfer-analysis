import logging

from pydantic import ValidationError

from report_generator.context.schemas import Context
from report_generator.llm import service as llm
from report_generator.llm import web
from report_generator.report.schemas import Report
from report_generator.sections.phase_05_business_models import prompts
from report_generator.sections.phase_05_business_models.schemas import (
    Asset,
    BusinessModels,
    Category,
    Evidence,
    Model,
    Models,
    Revision,
)
from report_generator.sections.phase_05_business_models.utils import (
    CRITERIA,
    backed,
    doubted,
    flat,
    grounded,
    labelled,
    rated,
    revised,
    scored,
    tempered,
    timed,
)
from report_generator.sections.service import fit, glossary
from report_generator.sections.utils import (
    described,
    in_parallel,
    own_documents,
    plain,
    separate_pages,
    within_budget,
)

log = logging.getLogger(__name__)

TOPIC = (
    "application product platform service customer user market industry cost benefit license transfer "
    "Anwendung Produkt Plattform Dienstleistung Kunde Nutzer Markt Industrie Kosten Nutzen Lizenz Transfer"
)
MAX_SEARCHES = 30
EVIDENCE_SEARCHES = 6
WORDS = {"name": 5, "product": 20, "solution": 20, "meaning": 20, "payer": 6, "revenue": 6, "example_offer": 12}


def build(context: Context, report: Report) -> BusinessModels:
    """Finds the core asset, then scores business models with sourced reasons."""
    overview, introduction, documents = report.overview, report.introduction, separate_pages(context.documents)
    budgeted = within_budget(context.documents, TOPIC)
    mine = within_budget(own_documents(context, report.profile), TOPIC)
    outputs = "\n".join(f"- {output.kind}: {item.name}" for output in introduction.outputs for item in output.items)
    concept = described(report.profile.concept if report.profile else None)
    task = prompts.ASSET_TASK.format(
        title=overview.title,
        subtitle=overview.subtitle,
        concept=concept,
        steps="\n".join(f"{n}. {step.title}: {step.text}" for n, step in enumerate(introduction.steps, 1)),
        outputs=outputs or "none",
        documents=mine,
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
        concept=concept,
        status=introduction.status,
        team="; ".join(f"{it.name} ({it.role})" for it in overview.institutions) or "unknown",
        beneficiaries="; ".join(f"{it.group}: {', '.join(it.benefits)}" for it in introduction.beneficiaries)
        or "unknown",
    )
    found, _ = web.research(task, Models, MAX_SEARCHES)
    labelled(found.categories)
    models = scored(found.models, len(found.categories))
    flat(models)
    texts = {document.name: plain(separate_pages([document])) for document in context.documents}
    asset_line = f"{asset.name}: {asset.product} {asset.solution}"
    in_parallel(lambda it: evidence(it, found.categories, asset_line, overview.title, budgeted, texts), models)
    tempered(models)
    timed(models)
    doubted(models)
    section = BusinessModels(asset=asset, categories=found.categories, models=models, glossary=found.glossary)
    return tidy(section, overview.title)


def evidence(
    model: Model, categories: list[Category], asset: str, title: str, documents: str, texts: dict[str, str]
) -> None:
    """Researches sourced facts for each criterion of one model."""
    offer = {
        "asset": asset,
        "name": categories[model.category - 1].name,
        "meaning": model.meaning,
        "payer": model.payer,
        "revenue": model.revenue,
    }
    task = prompts.EVIDENCE_TASK.format(
        **offer,
        title=title,
        scores="\n".join(f"- {name}: {getattr(model, name).score}/5, {getattr(model, name).why}" for name in CRITERIA),
        documents=documents,
    )
    try:
        found, seen = web.research(task, Evidence, EVIDENCE_SEARCHES)
    except (*llm.FAILED, ValidationError) as error:
        log.warning("business models: no evidence for %r (%r)", offer["name"], error)
        return
    for name in CRITERIA:
        getattr(model, name).points = backed(getattr(found, name), seen, texts)
    if not any(getattr(model, name).points for name in CRITERIA):
        return
    task = prompts.REVISION_TASK.format(**offer, criteria=rated(model))
    if revision := llm.attempt(task, Revision, f"business models: the reasons of {offer['name']!r} not checked"):
        revised(model, revision)


def tidy(section: BusinessModels, title: str) -> BusinessModels:
    """Fits the texts to their word limits and explains their terms."""
    items = [section.asset, *section.models]
    reasons = [getattr(model, name) for model in section.models for name in CRITERIA]
    fit(
        [
            *[(it, name, words) for it in items for name, words in WORDS.items() if getattr(it, name, None)],
            *[(category, "name", 3) for category in section.categories],
            *[(reason, "why", 20) for reason in reasons],
            *[(point, "text", 15) for reason in reasons for point in reason.points],
        ]
    )
    used = " ".join(
        [
            *(getattr(it, name, None) or "" for it in items for name in WORDS),
            *(it.name for it in section.categories),
            *(reason.why for reason in reasons),
            *(point.text for reason in reasons for point in reason.points),
        ]
    )
    section.glossary = glossary(section.glossary, used, title)
    return section
