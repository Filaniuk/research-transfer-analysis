import logging
import re
from urllib.parse import urlparse

from report_generator.llm.utils import host, results_text, shown
from report_generator.retrieval.schemas import Document
from report_generator.sections.phase_04_problems.schemas import Advice, Problem, Remaining, Risk
from report_generator.sections.utils import REFERENCE, parts, proper, quoted, separate_pages, whole, words

log = logging.getLogger(__name__)

STATUSES = ("solved", "partial", "open")
MAX_PROBLEMS, MAX_RISKS, PER_STEP, UNSOLVED_PER_SOURCE = 13, 4, 4, 3
ADDRESS = re.compile(r"https?://\S+")
YEAR = re.compile(r"\b(?:19|20)\d{2}\b")
CREDIT = re.compile(rf"\bet al\b\.?|{YEAR.pattern}", re.IGNORECASE)
NOT_SOURCES = "github.com gitlab. medium.com reddit. youtube. linkedin. stackoverflow. blogspot. preprints.org".split()


def sources(documents: list[Document], pages: dict[str, str], seen: dict[str, dict]) -> dict[str, str]:
    """Each source's text by document name or URL."""
    texts = {document.name: separate_pages([document]) for document in documents}
    return texts | {url: hit["content"] for url, hit in seen.items()} | pages


def reviewed(problems: dict[str, Problem], items: list[Remaining], texts: dict[str, str]) -> None:
    """Marks the problems the review found partly solved."""
    for it in items:
        problem = problems.get(it.key.strip().upper())
        if problem is None or not it.partial or problem.status == "partial":
            continue
        if not quoted(it.quote, texts.get(problem.origin, "")):
            log.info("problems: %r stays %s, its source does not show it partly solved", problem.title, problem.status)
            continue
        if problem.status == "open":
            problem.done, problem.done_quote, problem.approach = it.done, it.quote, it.approach
        problem.status, problem.reason = "partial", it.reason or problem.reason


def merged(problems: list[Problem], items: list[Remaining]) -> list[Problem]:
    """Drops the problems the review found to be duplicates."""
    keys = {f"P{n}": n for n in range(1, len(problems) + 1)}
    later = set()
    for it in items:
        own, other = keys.get(it.key.strip().upper()), keys.get(it.same_as.strip().upper())
        if not (own and other and other < own):
            continue
        problem, earlier = problems[own - 1], problems[other - 1]
        if akin(problem, earlier):
            log.info("problems: dropped %r, the same cause as %r", problem.title, earlier.title)
            later.add(own)
        else:
            log.info("problems: kept %r, no word in common with %r", problem.title, earlier.title)
    return [problem for n, problem in enumerate(problems, 1) if n not in later]


def akin(later: Problem, earlier: Problem) -> bool:
    """Whether the later problem shares a word stem with the earlier one or its solution."""
    texts = (f"{later.title} {later.impact}", " ".join([earlier.title, earlier.impact, earlier.done, earlier.reason]))
    said, known = ({word[:6] for word in re.findall(r"\w{6,}", text.casefold())} for text in texts)
    return bool(said & known)


def under_review(entry: tuple[str, Problem]) -> str:
    """One problem for the review task, with its status and solution."""
    key, problem = entry
    done = f" Solved by: {problem.done}" if problem.done else ""
    left = f" Still open: {problem.reason}" if problem.status != "solved" and problem.reason else ""
    return f"{key}. [{problem.status}] {problem.title}: {problem.impact}{done}{left}"


def repeated(reason: str, done: str) -> bool:
    """Whether at least half of the reason's words stand in the solution already."""
    said, shown_words = (set(re.findall(r"\w{4,}", text.casefold())) for text in (reason, done))
    return bool(said) and 2 * len(said & shown_words) >= len(said)


def listed(entry: tuple[str, Problem]) -> str:
    """One problem for the advice task, with its current approach and what is missing."""
    key, problem = entry
    done = f" Current approach: {problem.done} Still missing: {problem.reason}" if problem.done else ""
    return f"{key}. {problem.title}: {problem.impact}{done}"


def quote_of(item: Problem | Risk) -> str:
    return item.evidence if isinstance(item, Problem) else item.basis


def grounded_problems(problems: list[Problem], texts: dict[str, str], steps: list[str]) -> list[Problem]:
    """The most severe problems the sources show, capped per step and source."""
    kept = []
    for problem in ranked(located(problems, texts), steps):
        solution = any(quoted(problem.done_quote, text) for text in texts.values())
        if problem.status not in STATUSES or problem.status != "open" and not solution:
            log.info("problems: %r counts as open, the sources do not show a solution", problem.title)
            problem.reason = problem.reason if problem.status == "partial" else ""
            problem.status, problem.done, problem.approach = "open", "", ""
        unsolved = [it for it in kept if it.origin == problem.origin and it.status != "solved"]
        if sum(it.step == problem.step for it in kept) == PER_STEP:
            log.info("problems: dropped %r, its step already has %d problems", problem.title, PER_STEP)
        elif problem.status != "solved" and len(unsolved) == UNSOLVED_PER_SOURCE:
            log.info("problems: dropped %r, its source already has %d unsolved", problem.title, UNSOLVED_PER_SOURCE)
        else:
            kept.append(problem)
    return kept[:MAX_PROBLEMS]


def grounded_risks(risks: list[Risk], texts: dict[str, str], steps: list[str], quotes: list[str]) -> list[Risk]:
    """The most severe risks the sources show."""
    taken = ["".join(parts(quote)) for quote in quotes]
    fresh = []
    for risk in risks:
        basis = "".join(parts(risk.basis))
        if basis and any(basis in it or it in basis for it in taken if it):
            log.info("problems: dropped risk %r, its passage is a problem's", risk.title)
        else:
            fresh.append(risk)
    return ranked(located(fresh, texts), steps)[:MAX_RISKS]


def ranked[T: Problem | Risk](items: list[T], steps: list[str]) -> list[T]:
    """Each title once, most severe first."""
    for item in items:
        for name, value in item:
            if isinstance(value, str):
                setattr(item, name, " ".join(value.split()))
        item.severity = min(max(item.severity, 1), 5)
        item.step = item.step if item.step in range(1, len(steps) + 1) else None
        item.affects = steps[item.step - 1] if item.step else ""
    unique = {item.title.casefold(): item for item in reversed(items)}
    return sorted(unique.values(), key=lambda item: -item.severity)


def located[T: Problem | Risk](items: list[T], texts: dict[str, str]) -> list[T]:
    """Keeps items whose quote stands in a source, with that source."""
    kept = []
    for item in items:
        holders = [name for name, text in texts.items() if quoted(quote_of(item), text)]
        if holders:
            item.origin = item.found_in if item.found_in in holders else holders[0]
            kept.append(item)
        else:
            log.info("problems: dropped %r, the sources do not show it", item.title)
    return kept


def credited(entries: list[Problem | Risk], pages: dict[str, str]) -> None:
    """Drops links whose page does not name the source's authors."""
    for entry in entries:
        if entry.url and entry.source == host(entry.url):
            continue
        found = words(proper(CREDIT.sub("", entry.source or "")))
        page = pages.get(entry.url or "", "").casefold()
        named = all(re.search(rf"(?<![^\W\d_]){re.escape(word)}(?![^\W\d_])", page) for word in found)
        if entry.url and not (found and named):
            log.info("problems: dropped link %s, its page does not name %r", entry.url, entry.source)
            entry.source, entry.url = None, None


def advise(entries: dict[str, Problem | Risk], advice: list[Advice], seen: dict[str, dict], own: list[str]) -> None:
    """The first suggestion per entry, linked only if the link fits."""
    found = results_text(seen).casefold()
    for it in advice:
        entry = entries.get(it.key.strip().upper())
        if entry is None or entry.suggestion or not it.suggestion.strip():
            continue
        entry.suggestion, entry.approach = it.suggestion, it.approach
        written = ADDRESS.search(it.source or "")
        url = it.url or (written and written.group())
        source = REFERENCE.sub("", ADDRESS.sub("", it.source or "")).strip(" ,;")
        title = seen.get(url or "", {}).get("title", "")
        if ours := next((name for name in own if whole(name, title)), None):
            log.info("problems: dropped link %s, the page is about the project's own %r", url, ours)
        elif url and not any(it in urlparse(url).netloc for it in NOT_SOURCES) and shown(url, found):
            entry.source, entry.url = source if YEAR.search(source) else host(url), url
