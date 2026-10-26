from report_generator.context.schemas import Context
from report_generator.evidence.service import separate_pages
from report_generator.llm import web
from report_generator.llm.utils import results_text
from report_generator.report.schemas import Report
from report_generator.sections.phase_03_relevant_articles import prompts
from report_generator.sections.phase_03_relevant_articles.schemas import RelevantArticles
from report_generator.sections.phase_03_relevant_articles.utils import checked
from report_generator.sections.utils import fit, sheet


def build(context: Context, report: Report) -> RelevantArticles:
    """The most relevant articles by other researchers, each with why it helps the project and a checked link."""
    overview, profile = report.overview, report.profile
    people = [lead.name for lead in overview.leads] + [fact.value for fact in profile.facts if fact.topic == "team"]
    task = prompts.ARTICLES_TASK.format(
        title=overview.title,
        subtitle=overview.subtitle,
        people="; ".join(people) or "unknown",
        profile=sheet(profile),
        documents=separate_pages(context.documents),
    )
    relevant_articles, seen = web.research(task, RelevantArticles, 12)
    relevant_articles.articles = checked(relevant_articles.articles, results_text(seen), people)
    fit([(article, "why", 20) for article in relevant_articles.articles])
    return relevant_articles
