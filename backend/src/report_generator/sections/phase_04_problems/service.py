import logging
from concurrent.futures import ThreadPoolExecutor

from pydantic import ValidationError

from report_generator.context.schemas import Context
from report_generator.llm import service as llm
from report_generator.llm import web
from report_generator.report.schemas import Report
from report_generator.sections.phase_02_introduction.service import read
from report_generator.sections.phase_02_introduction.utils import ended
from report_generator.sections.phase_04_problems import prompts
from report_generator.sections.phase_04_problems.schemas import (
    Advices,
    Difficulties,
    Findings,
    Original,
    Problem,
    Problems,
    Review,
    Risk,
)
from report_generator.sections.phase_04_problems.utils import (
    advise,
    credited,
    grounded_problems,
    grounded_risks,
    listed,
    merged,
    quote_of,
    quoted,
    reviewed,
    sources,
    under_review,
)
from report_generator.sections.utils import fit, glossary, own_documents, plain, sheet, within_budget

log = logging.getLogger(__name__)

TOPIC = (
    "limitation problem challenge difficulty risk error failure future work open issue "
    "Grenzen Einschränkung Problem Herausforderung Schwierigkeit Risiko Fehler Ausblick offen"
)
PROBLEM_SEARCHES, RISK_SEARCHES, ADVICE_SEARCHES, MAX_PAGES, PAGE_CHARS = 30, 13, 15, 12, 6000
GLOSSARY_LIMIT = 8
WORDS = {"title": 6, "impact": 20, "reason": 15, "done": 20, "suggestion": 25, "approach": 4, "source": 5}


def build(context: Context, report: Report) -> Problems:
    """Finds the problems and risks in the sources and a solution for each open one."""
    overview, introduction, past = report.overview, report.introduction, ended(report.overview.period)
    items = [item for output in introduction.outputs for item in output.items]
    project = {
        "title": overview.title,
        "subtitle": overview.subtitle,
        "period": overview.period or "unknown",
        "problem": introduction.logic.problem,
        "approach": introduction.logic.approach,
        "goal": introduction.logic.goal,
        "steps": "\n".join(f"{n}. {step.title}: {step.text}" for n, step in enumerate(introduction.steps, 1)),
        "profile": sheet(report.profile),
    }
    pages = read(list(dict.fromkeys(it.url for it in items if it.url))[:MAX_PAGES], {})
    project["pages"] = "\n\n".join(f"# Page: {url}\n{text[:PAGE_CHARS]}" for url, text in pages.items()) or "None."
    task = prompts.PROBLEMS_TASK.format(
        **project,
        tense=prompts.PAST if past else prompts.PRESENT,
        outputs="\n".join(f"- {it.kind}: {it.name}" + (f" – {it.about}" if it.about else "") for it in items)
        or "None.",
        documents=within_budget(own_documents(context, report.profile), TOPIC),
    )
    found, seen = web.research(task, Findings, PROBLEM_SEARCHES)
    raw = sources(context.documents, pages, seen)
    steps = [step.title for step in introduction.steps]
    originals(found.problems, raw)
    texts = {name: plain(text) for name, text in raw.items()}
    problems = grounded_problems(found.problems, texts, steps)
    problems = review(problems, raw, texts, [*(it.origin for it in problems), *pages], overview.title)

    task = prompts.RISKS_TASK.format(
        **project,
        tense=prompts.PAST_RISKS if past else prompts.PRESENT_RISKS,
        problems="\n".join(f"- {it.title}: {it.impact}" for it in problems) or "none",
    )
    difficulties, more = web.research(task, Difficulties, RISK_SEARCHES)
    raw |= {url: hit["content"] for url, hit in more.items() if url not in raw}
    originals(difficulties.risks, raw)
    texts = {name: plain(text) for name, text in raw.items()}
    section = Problems(
        problems=problems,
        risks=grounded_risks(difficulties.risks, texts, steps, [it.evidence for it in found.problems]),
        glossary=found.glossary + difficulties.glossary,
    )
    problems = {f"P{n}": it for n, it in enumerate(section.problems, 1) if it.status != "solved"}
    risks = {f"R{n}": it for n, it in enumerate(section.risks, 1)}
    if problems or risks:
        people = [lead.name for lead in overview.leads]
        people += [fact.value for fact in report.profile.facts if fact.topic == "team"]
        own = [overview.title, *(it.name for it in items)]
        task = prompts.ADVICE_TASK.format(
            **project,
            people="; ".join(people) or "unknown",
            results="; ".join(own),
            problems="\n".join(map(listed, problems.items())),
            risks="\n".join(f"{key}. {it.title}: {it.impact}" for key, it in risks.items()) or "none",
        )
        advices, seen = web.research(task, Advices, ADVICE_SEARCHES)
        advise(problems | risks, advices.advice, seen, own)
        entries = [*problems.values(), *risks.values()]
        credited(entries, read(list(dict.fromkeys(it.url for it in entries if it.url)), seen))
        section.glossary += advices.glossary
    if dropped := [risk.title for risk in section.risks if not risk.suggestion]:
        log.info("problems: dropped risks %s, no suggestion how to prevent them", dropped)
    section.risks = [risk for risk in section.risks if risk.suggestion]
    if not section.problems and not section.risks:
        log.warning("problems: the sources show no problems, the section stays empty")
    return tidy(section, overview.title)


def originals(items: list[Problem | Risk], raw: dict[str, str]) -> None:
    """Replaces a quote missing from its source with the original."""
    lost = [it for it in items if it.found_in in raw and not quoted(quote_of(it), plain(raw[it.found_in]))]

    def original(item: Problem | Risk) -> str:
        task = prompts.ORIGINAL_TASK.format(quote=quote_of(item), name=item.found_in, text=raw[item.found_in])
        try:
            return llm.complete([{"role": "user", "content": task}], Original, thinking=False).passage
        except (*llm.FAILED, ValidationError) as error:
            log.warning("problems: no original passage for %r (%r)", item.title, error)
            return ""

    with ThreadPoolExecutor(len(lost) or 1) as pool:
        for item, passage in zip(lost, pool.map(original, lost)):
            if passage.strip():
                log.info("problems: %r quotes its source's own words now", item.title)
                setattr(item, "evidence" if isinstance(item, Problem) else "basis", passage)


def review(
    problems: list[Problem], raw: dict[str, str], texts: dict[str, str], names: list[str], title: str
) -> list[Problem]:
    """Has the model mark problems as partly solved or as duplicates."""
    if not problems:
        return problems
    keyed = {f"P{n}": it for n, it in enumerate(problems, 1)}
    task = prompts.REVIEW_TASK.format(
        title=title,
        problems="\n".join(map(under_review, keyed.items())),
        sources="\n\n".join(f"## {name}\n{raw[name]}" for name in dict.fromkeys(names) if name in raw),
    )
    try:
        items = llm.complete([{"role": "user", "content": task}], Review).items
    except (*llm.FAILED, ValidationError) as error:
        log.warning("problems: not checked for being partly solved (%r)", error)
        return problems
    reviewed(keyed, items, texts)
    return merged(problems, items)


def tidy(section: Problems, title: str) -> Problems:
    """Fits the texts to their word limits and explains their terms."""
    items = section.problems + section.risks
    fit([(it, name, words) for it in items for name, words in WORDS.items() if getattr(it, name, None)])
    used = " ".join(getattr(it, name, None) or "" for it in items for name in WORDS if name != "source")
    section.glossary = glossary(section.glossary, used, title, GLOSSARY_LIMIT)
    fit([(entry, "explanation", 12) for entry in section.glossary])
    return section
