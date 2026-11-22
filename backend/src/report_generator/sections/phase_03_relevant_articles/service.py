from report_generator.context.schemas import Context
from report_generator.evidence.service import separate_pages
from report_generator.llm import web
from report_generator.report.schemas import Report
from report_generator.sections.phase_02_introduction.service import read
from report_generator.sections.phase_03_relevant_articles import prompts
from report_generator.sections.phase_03_relevant_articles.schemas import RelevantArticles
from report_generator.sections.phase_03_relevant_articles.utils import checked, own, paged, results, topics, unnamed
from report_generator.sections.utils import fit, sheet

SEARCHES = 16


def build(context: Context, report: Report) -> RelevantArticles:
    """The most relevant articles by other researchers, each with why it helps the project and a checked link."""
    people, ours, sites = own(report)
    task = prompts.ARTICLES_TASK.format(
        title=report.overview.title,
        subtitle=report.overview.subtitle,
        people="; ".join(people) or "unknown",
        ours="; ".join(ours) or "none",
        topics="; ".join(topics(report)) or "unknown",
        profile=sheet(report.profile),
        documents=separate_pages(context.documents),
    )
    relevant_articles, seen = web.research(task, RelevantArticles, SEARCHES)
    picks = [it for it in dict(relevant_articles.picks or {}).values() if it]
    if missing := [it.title for it in picks if not results(it, seen)]:
        seen = web.gather(missing) | seen
    pages = unnamed(picks, seen)
    seen = paged(seen, pages, read(list(pages.values()), seen))
    relevant_articles.articles, relevant_articles.picks = checked(picks, seen, people, ours, sites), None
    fit([(article, "why", 20) for article in relevant_articles.articles])
    return relevant_articles
