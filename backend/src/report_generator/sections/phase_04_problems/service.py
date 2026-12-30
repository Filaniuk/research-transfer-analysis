import logging

from report_generator.context.schemas import Context
from report_generator.llm import service as llm
from report_generator.llm import web
from report_generator.report.schemas import Report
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
    repeated,
    reviewed,
    sources,
    under_review,
)
from report_generator.sections.service import fit, glossary
from report_generator.sections.utils import ended, in_parallel, own_documents, plain, quoted, sheet, within_budget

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
    pages = web.read_results(list(dict.fromkeys(it.url for it in items if it.url))[:MAX_PAGES], {})
    project["pages"] = "\n\n".join(f"# Page: {url}\n{text[:PAGE_CHARS]}" for url, text in pages.items()) or "None."
    task = prompts.PROBLEMS_TASK.format(
        **project,
        tense=prompts.PAST if past else prompts.PRESENT,
        outputs="\n".join(f"- {it.kind}: {it.name}" + (f" – {it.about}" if it.about else "") for it in items)
        or "None.",
        documents=within_budget(own_documents(context, report.profile), TOPIC),
    )
    found, seen = web.research(task, Findings, PROBLEM_SEARCHES)
    if not found.problems:
        log.warning("problems: no problems in the answer, asking once more")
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
        credited(entries, web.read_results(list(dict.fromkeys(it.url for it in entries if it.url)), seen))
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
        answer = llm.attempt(task, Original, f"problems: no original passage for {item.title!r}", thinking=False)
        return answer.passage if answer else ""

    for item, passage in zip(lost, in_parallel(original, lost)):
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
    answer = llm.attempt(task, Review, "problems: not checked for being partly solved")
    if answer is None:
        return problems
    reviewed(keyed, answer.items, texts)
    return merged(problems, answer.items)


def tidy(section: Problems, title: str) -> Problems:
    """Fits the texts to their word limits and explains their terms."""
    items = section.problems + section.risks
    fit([(it, name, words) for it in items for name, words in WORDS.items() if getattr(it, name, None)])
    for it in section.problems:
        it.reason = "" if repeated(it.reason, it.done) else it.reason
    used = " ".join(getattr(it, name, None) or "" for it in items for name in WORDS if name != "source")
    section.glossary = glossary(section.glossary, used, title, GLOSSARY_LIMIT)
    return section
