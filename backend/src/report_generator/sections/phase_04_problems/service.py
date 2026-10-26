import logging

from report_generator.context.schemas import Context
from report_generator.evidence.service import separate_pages
from report_generator.llm import service as llm
from report_generator.llm import web
from report_generator.llm.utils import results_text
from report_generator.report.schemas import Report
from report_generator.sections.phase_04_problems import prompts
from report_generator.sections.phase_04_problems.schemas import Advices, Problem, Problems
from report_generator.sections.phase_04_problems.utils import advise, grounded_problems, grounded_risks
from report_generator.sections.utils import fit, glossary

log = logging.getLogger(__name__)

MAX_SEARCHES = 10
GLOSSARY_LIMIT = 8
WORDS = {"title": 6, "impact": 20, "reason": 15, "done": 20, "suggestion": 25, "approach": 4, "source": 5}


def build(context: Context, report: Report) -> Problems:
    """Problems and risks from the documents, then a web-backed solution for each one still open."""
    overview, introduction, documents = report.overview, report.introduction, separate_pages(context.documents)
    project = {
        "title": overview.title,
        "subtitle": overview.subtitle,
        "problem": introduction.logic.problem,
        "approach": introduction.logic.approach,
        "goal": introduction.logic.goal,
        "steps": "\n".join(f"{n}. {step.title}: {step.text}" for n, step in enumerate(introduction.steps, 1)),
    }
    task = prompts.PROBLEMS_TASK.format(**project, documents=documents)
    found = llm.complete([{"role": "user", "content": task}], Problems)
    steps = [step.title for step in introduction.steps]
    section = Problems(
        problems=grounded_problems(found.problems, documents, steps),
        risks=grounded_risks(found.risks, documents, steps),
        glossary=found.glossary,
    )
    problems = {f"P{n}": it for n, it in enumerate(section.problems, 1) if it.status != "solved"}
    risks = {f"R{n}": it for n, it in enumerate(section.risks, 1)}
    if problems or risks:
        people = [lead.name for lead in overview.leads]
        people += [fact.value for fact in report.profile.facts if fact.topic == "team"]
        task = prompts.ADVICE_TASK.format(
            **project,
            people="; ".join(people) or "unknown",
            problems="\n".join(map(listed, problems.items())),
            risks="\n".join(f"{key}. {it.title}: {it.impact}" for key, it in risks.items()) or "none",
        )
        advices, seen = web.research(task, Advices, MAX_SEARCHES)
        advise(problems | risks, advices.advice, results_text(seen).casefold())
        section.glossary += advices.glossary
    dropped = [risk.title for risk in section.risks if not risk.suggestion]
    if dropped:
        log.info("problems: dropped risks %s, no suggestion how to prevent them", dropped)
    section.risks = [risk for risk in section.risks if risk.suggestion]
    if not section.problems and not section.risks:
        log.warning("problems: the documents show no problems, the section stays empty")
    return tidy(section, overview.title)


def listed(entry: tuple[str, Problem]) -> str:
    """One problem for the advice task, with its current approach and what is still missing."""
    key, problem = entry
    done = f" Current approach: {problem.done} Still missing: {problem.reason}" if problem.done else ""
    return f"{key}. {problem.title}: {problem.impact}{done}"


def tidy(section: Problems, title: str) -> Problems:
    """Fits the texts to their word limits and explains their terms."""
    items = section.problems + section.risks
    fit([(it, name, words) for it in items for name, words in WORDS.items() if getattr(it, name, None)])
    used = " ".join(getattr(it, name, None) or "" for it in items for name in WORDS if name != "source")
    section.glossary = glossary(section.glossary, used, title, GLOSSARY_LIMIT)
    fit([(entry, "explanation", 12) for entry in section.glossary])
    return section
