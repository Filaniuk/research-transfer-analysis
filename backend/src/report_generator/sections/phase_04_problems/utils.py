import logging
from urllib.parse import urlparse

from report_generator.evidence.service import plain
from report_generator.llm.utils import shown
from report_generator.sections.phase_04_problems.schemas import Advice, Problem, Risk

log = logging.getLogger(__name__)

STATUSES = ("solved", "partial", "open")
NOT_SOURCES = "github. gitlab. medium.com reddit. youtube. linkedin. stackoverflow. blogspot. preprints.org".split()


def grounded_problems(problems: list[Problem], documents: str, steps: list[str]) -> list[Problem]:
    """Problems the documents show, most severe first, at most 2 per step and 6 in all."""
    text, kept = plain(documents), []
    for problem in ranked([it for it in problems if evidenced(it, it.evidence, text)], steps):
        if problem.status not in STATUSES or problem.status != "open" and not quoted(problem.done_quote, text):
            log.info("problems: %r counts as open, the documents do not show a solution", problem.title)
            problem.status, problem.reason, problem.done, problem.approach = "open", "", "", ""
        if sum(it.step == problem.step for it in kept) < 2:
            kept.append(problem)
        else:
            log.info("problems: dropped %r, its step already has 2 problems", problem.title)
    return kept[:6]


def grounded_risks(risks: list[Risk], documents: str, steps: list[str]) -> list[Risk]:
    """Risks from work the documents plan, most severe first, at most 4."""
    text = plain(documents)
    return ranked([it for it in risks if evidenced(it, it.basis, text)], steps)[:4]


def ranked[T: Problem | Risk](items: list[T], steps: list[str]) -> list[T]:
    """Each title once with severity 1 to 5 and its step's title, most severe first."""
    for item in items:
        item.severity = min(max(item.severity, 1), 5)
        item.step = item.step if item.step in range(1, len(steps) + 1) else None
        item.affects = steps[item.step - 1] if item.step else ""
    unique = {item.title.casefold(): item for item in reversed(items)}
    return sorted(unique.values(), key=lambda item: -item.severity)


def evidenced(item: Problem | Risk, quote: str, text: str) -> bool:
    if not quoted(quote, text):
        log.info("problems: dropped %r, the documents do not show it", item.title)
    return quoted(quote, text)


def advise(entries: dict[str, Problem | Risk], advice: list[Advice], found: str) -> None:
    """The first suggestion per entry; its link only if found in the search and no blog or repository."""
    for it in advice:
        entry = entries.get(it.key.strip().upper())
        if entry is None or entry.suggestion or not it.suggestion.strip():
            continue
        entry.suggestion, entry.approach = it.suggestion, it.approach
        if it.url and not any(host in urlparse(it.url).netloc for host in NOT_SOURCES) and shown(it.url, found):
            entry.source, entry.url = it.source or urlparse(it.url).netloc, it.url


def quoted(quote: str, text: str) -> bool:
    return bool(plain(quote)) and plain(quote) in text
