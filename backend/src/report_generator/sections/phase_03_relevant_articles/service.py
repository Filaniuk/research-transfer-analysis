import logging

from report_generator.context.schemas import Context
from report_generator.llm import web
from report_generator.report.schemas import Report
from report_generator.sections.phase_03_relevant_articles import prompts
from report_generator.sections.phase_03_relevant_articles.schemas import RelevantArticles
from report_generator.sections.phase_03_relevant_articles.utils import checked, own, picked, results, topics
from report_generator.sections.service import fit
from report_generator.sections.utils import sheet, within_budget

log = logging.getLogger(__name__)

SEARCHES = 20
TOPIC = "related work state literature study method approach Stand Technik Literatur Studie Methode Ansatz"


def build(context: Context, report: Report) -> RelevantArticles:
    """Finds the most relevant articles by other researchers, each with a checked link."""
    people, ours, sites = own(report)
    subjects = "; ".join(topics(report))
    task = prompts.ARTICLES_TASK.format(
        title=report.overview.title,
        subtitle=report.overview.subtitle,
        people="; ".join(people) or "unknown",
        ours="; ".join(ours) or "none",
        topics=subjects or "unknown",
        profile=sheet(report.profile),
        documents=within_budget(context.documents, f"{TOPIC} {subjects}"),
    )
    relevant_articles, seen = web.research(task, RelevantArticles, SEARCHES)
    picks = picked(relevant_articles)
    if not picks:
        log.warning("relevant_articles: no articles in the answer, asking once more")
        relevant_articles, seen = web.research(task, RelevantArticles, SEARCHES)
        picks = picked(relevant_articles)
    if missing := [it.title for it in picks if not results(it, seen)]:
        seen = web.gather(missing) | seen
    team = [person.name for person in [*report.overview.leads, *report.overview.researchers]]
    relevant_articles.articles, relevant_articles.picks = checked(picks, seen, ours, sites, team), None
    fit([(article, "why", 20) for article in relevant_articles.articles])
    return relevant_articles
