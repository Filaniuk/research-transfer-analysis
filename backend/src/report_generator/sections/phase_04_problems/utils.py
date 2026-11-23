import logging
import re
from urllib.parse import urlparse

from report_generator.evidence.service import plain, separate_pages
from report_generator.llm.utils import host, results_text, shown
from report_generator.retrieval.schemas import Document
from report_generator.sections.phase_01_overview.utils import words
from report_generator.sections.phase_02_introduction.utils import proper
from report_generator.sections.phase_04_problems.schemas import Advice, Problem, Remaining, Risk

log = logging.getLogger(__name__)

STATUSES = ("solved", "partial", "open")
ELLIPSIS = re.compile(r"…|\.\.\.")
REFERENCE = re.compile(r"\s*\([^()]*\)\s*$")
ADDRESS = re.compile(r"https?://\S+")
YEAR = re.compile(r"\b(?:19|20)\d{2}\b")
CREDIT = re.compile(rf"\bet al\b\.?|{YEAR.pattern}", re.IGNORECASE)
NOT_SOURCES = "github.com gitlab. medium.com reddit. youtube. linkedin. stackoverflow. blogspot. preprints.org".split()


def sources(documents: list[Document], pages: dict[str, str], seen: dict[str, dict]) -> dict[str, str]:
    """Each source's text by document name or URL, documents first; a read page over its excerpt."""
    texts = {document.name: separate_pages([document]) for document in documents}
    return texts | {url: hit["content"] for url, hit in seen.items()} | pages


def reviewed(problems: dict[str, Problem], items: list[Remaining], texts: dict[str, str]) -> None:
    """Marks a problem partly solved when its own source quotes the other half; texts through plain()."""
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


def under_review(entry: tuple[str, Problem]) -> str:
    """One problem for the review task, with its status and solution."""
    key, problem = entry
    done = f" Solved by: {problem.done}" if problem.done else ""
    return f"{key}. [{problem.status}] {problem.title}: {problem.impact}{done}"


def listed(entry: tuple[str, Problem]) -> str:
    """One problem for the advice task, with its current approach and what is missing."""
    key, problem = entry
    done = f" Current approach: {problem.done} Still missing: {problem.reason}" if problem.done else ""
    return f"{key}. {problem.title}: {problem.impact}{done}"


def quote_of(item: Problem | Risk) -> str:
    return item.evidence if isinstance(item, Problem) else item.basis


def parts(quote: str) -> list[str]:
    """The quote's parts between ellipses through plain(), a trailing reference left out."""
    return [plain(part) for part in ELLIPSIS.split(REFERENCE.sub("", quote))]


def quoted(quote: str, text: str) -> bool:
    """Every part of the quote in the text, already through plain()."""
    found = parts(quote)
    return any(found) and all(part in text for part in found if part)


def grounded_problems(problems: list[Problem], texts: dict[str, str], steps: list[str]) -> list[Problem]:
    """Problems the sources show, most severe first: at most 3 per step, 2 unsolved per source, 8 in all."""
    kept = []
    for problem in ranked(located(problems, texts), steps):
        solution = any(quoted(problem.done_quote, text) for text in texts.values())
        if problem.status not in STATUSES or problem.status != "open" and not solution:
            log.info("problems: %r counts as open, the sources do not show a solution", problem.title)
            # a partial one's 'what remains' still holds
            problem.reason = problem.reason if problem.status == "partial" else ""
            problem.status, problem.done, problem.approach = "open", "", ""
        unsolved = [it for it in kept if it.origin == problem.origin and it.status != "solved"]
        if sum(it.step == problem.step for it in kept) == 3:
            log.info("problems: dropped %r, its step already has 3 problems", problem.title)
        elif problem.status != "solved" and len(unsolved) == 2:
            log.info("problems: dropped %r, its source already has 2 unsolved problems", problem.title)
        else:
            kept.append(problem)
    return kept[:8]


def grounded_risks(risks: list[Risk], texts: dict[str, str], steps: list[str], quotes: list[str]) -> list[Risk]:
    """The 2 most severe risks the sources show, none quoting a problem's passage."""
    taken = ["".join(parts(quote)) for quote in quotes]
    fresh = []
    for risk in risks:
        basis = "".join(parts(risk.basis))
        if basis and any(basis in it or it in basis for it in taken if it):
            log.info("problems: dropped risk %r, its passage is a problem's", risk.title)
        else:
            fresh.append(risk)
    return ranked(located(fresh, texts), steps)[:2]


def ranked[T: Problem | Risk](items: list[T], steps: list[str]) -> list[T]:
    """Each title once, severity 1 to 5, its step's title, most severe first; no-break spaces made plain to wrap."""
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
    """Items whose quote stands in a source, that source as origin, the named one first."""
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
    """Drops links whose page does not name the source's authors, e.g. 'Kocabas' of 'Kocabas et al. 2024'."""
    for entry in entries:
        if entry.url and entry.source == host(entry.url):
            continue
        found = words(proper(CREDIT.sub("", entry.source or "")))
        page = pages.get(entry.url or "", "").casefold()
        named = all(re.search(rf"(?<![^\W\d_]){re.escape(word)}(?![^\W\d_])", page) for word in found)
        if entry.url and not (found and named):
            log.info("problems: dropped link %s, its page does not name %r", entry.url, entry.source)
            entry.source, entry.url = None, None


def whole(name: str, text: str) -> bool:
    """Whole name, any case: 'HABIT' in 'HABIT: Human', not 'VR-Simulation' in 'Simulation-Based'."""
    return bool(name.strip()) and bool(re.search(rf"(?<!\w){re.escape(name.casefold())}(?!\w)", text.casefold()))


def advise(entries: dict[str, Problem | Risk], advice: list[Advice], seen: dict[str, dict], own: list[str]) -> None:
    """First suggestion per entry; its link only if searched, no blog or repository, not about an own result (own);
    a source without a year becomes the site."""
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
