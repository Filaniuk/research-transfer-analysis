import logging

from report_generator.context.schemas import Context
from report_generator.evidence.service import separate_pages
from report_generator.llm import service as llm
from report_generator.llm import web
from report_generator.llm.utils import results_text
from report_generator.report.schemas import Report
from report_generator.sections.phase_05_business_models import prompts
from report_generator.sections.phase_05_business_models.schemas import Asset, BusinessModels, Models
from report_generator.sections.phase_05_business_models.utils import WEIGHTS, grounded, scored
from report_generator.sections.utils import fit, glossary

log = logging.getLogger(__name__)

MAX_SEARCHES = 20
MAX_CATEGORIES = 10
WORDS = {
    "name": 5,
    "product": 20,
    "solution": 20,
    "meaning": 20,
    "payer": 6,
    "revenue": 6,
    "example_offer": 12,
    "verdict": 25,
}


def build(context: Context, report: Report) -> BusinessModels:
    """The core asset from the documents, then the business models scored with sourced reasons from the web."""
    overview, introduction, documents = report.overview, report.introduction, separate_pages(context.documents)
    outputs = "\n".join(f"- {output.label}: {item.name}" for output in introduction.outputs for item in output.items)
    task = prompts.ASSET_TASK.format(
        title=overview.title,
        subtitle=overview.subtitle,
        steps="\n".join(f"{n}. {step.title}: {step.text}" for n, step in enumerate(introduction.steps, 1)),
        outputs=outputs or "none",
        documents=documents,
    )
    asset = grounded(llm.complete([{"role": "user", "content": task}], Asset), documents)
    if asset is None:
        return BusinessModels()
    task = prompts.MODELS_TASK.format(
        title=overview.title,
        subtitle=overview.subtitle,
        asset=f"{asset.name} (access: {asset.access}): {asset.product} {asset.solution}",
        problem=introduction.logic.problem,
        approach=introduction.logic.approach,
        goal=introduction.logic.goal,
        beneficiaries="; ".join(f"{it.group}: {it.benefit}" for it in introduction.beneficiaries) or "unknown",
    )
    found, seen = web.research(task, Models, MAX_SEARCHES)
    categories = found.categories[:MAX_CATEGORIES]
    own = [overview.title, *(institution.name for institution in overview.institutions)]
    models = scored(found.models, len(categories), results_text(seen).casefold(), own)
    if not models:
        log.warning("business models: no model of a listed category, the section shows the asset only")
    section = BusinessModels(
        asset=asset, categories=categories, models=models, glossary=found.glossary, weights=WEIGHTS
    )
    return tidy(section, overview.title)


def tidy(section: BusinessModels, title: str) -> BusinessModels:
    """Fits the texts to their word limits and explains their terms."""
    items = [section.asset, *section.models]
    reasons = [getattr(model, name) for model in section.models for name in WEIGHTS]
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
