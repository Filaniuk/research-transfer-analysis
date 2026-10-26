from concurrent.futures import ThreadPoolExecutor

from report_generator.context.schemas import Context
from report_generator.evidence.service import plain, separate_pages
from report_generator.llm import web
from report_generator.llm.utils import results_text
from report_generator.report.schemas import Report
from report_generator.sections.phase_02_introduction import prompts
from report_generator.sections.phase_02_introduction.schemas import Introduction, Results
from report_generator.sections.phase_02_introduction.utils import ended, evidenced
from report_generator.sections.utils import fit, glossary, sheet


def build(context: Context, report: Report) -> Introduction:
    """Texts and results in two parallel research calls, each with the searches it needs."""
    overview, profile = report.overview, report.profile
    material, facts = separate_pages(context.documents), sheet(profile)
    project = {
        "title": overview.title,
        "subtitle": overview.subtitle,
        "period": overview.period or "unknown",
        "profile": facts,
        "documents": material,
    }
    kpis = ", ".join(f"{kpi.label} {kpi.value}" for kpi in overview.kpis) or "none"
    calls = [
        (prompts.INTRODUCTION_TASK.format(**project, kpis=kpis), Introduction, 10),
        (prompts.OUTPUTS_TASK.format(**project), Results, 15),
    ]
    with ThreadPoolExecutor(len(calls)) as pool:
        [(introduction, seen), (results, more)] = pool.map(lambda call: web.research(*call), calls)
    introduction.outputs = results.outputs
    listed = plain(" ".join(f"{fact.value} {fact.quote}" for fact in profile.facts if fact.topic == "outputs"))
    return tidy(introduction, material + facts + results_text(seen | more), overview.period, listed, overview.title)


def tidy(
    introduction: Introduction, material: str, period: str | None, listed: str = "", title: str = ""
) -> Introduction:
    """Checks formats and evidence, fits texts to their limits and explains their terms.

    listed: the fact sheet's outputs; an undated result counts only if listed. title: never explained as a term.
    """
    text = " ".join(material.split()).casefold()
    introduction.steps = introduction.steps[:6]
    for step in introduction.steps:
        step.technologies = step.technologies[:4]
    outputs = [output for output in introduction.outputs if not (output.planned and ended(period))]
    for output in outputs:
        since = None if output.planned or not period else period[3:7]
        output.items = evidenced(output.items, text, since, listed)
    introduction.outputs = [output for output in outputs if output.items][:4]
    introduction.beneficiaries = introduction.beneficiaries[:3]

    logic = introduction.logic
    fit(
        [
            (introduction, "summary", 30),
            (introduction, "status", 30),
            *[(logic, part, 12) for part in ("problem", "approach", "goal")],
            *[(step, part, words) for step in introduction.steps for part, words in (("title", 4), ("text", 20))],
            *[(output, "label", 3) for output in introduction.outputs],
            *[(item, "name", 4) for output in introduction.outputs for item in output.items],
            *[(it, part, words) for it in introduction.beneficiaries for part, words in (("group", 3), ("benefit", 8))],
        ]
    )
    steps = [part for step in introduction.steps for part in (step.title, step.text)]
    labels = [output.label for output in introduction.outputs]
    groups = [part for it in introduction.beneficiaries for part in (it.group, it.benefit)]
    prose = " ".join(
        [introduction.summary, logic.problem, logic.approach, logic.goal, introduction.status, *steps, *labels, *groups]
    )
    technologies = " ".join(name for step in introduction.steps for name in step.technologies)
    introduction.glossary = glossary(introduction.glossary, f"{prose} {technologies}", title, prose=prose)
    fit([(entry, "explanation", 12) for entry in introduction.glossary])
    return introduction
