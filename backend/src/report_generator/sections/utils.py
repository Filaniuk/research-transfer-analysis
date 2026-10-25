from report_generator.llm import service as llm
from report_generator.sections.phase_00_profile import prompts
from report_generator.sections.phase_00_profile.schemas import Fact, Profile


def sheet(profile: Profile) -> str:
    """The fact sheet as material for the sections after it."""
    return prompts.SHEET.format(
        documents="\n".join(f"- {source.name}: {source.kind}, {source.about}" for source in profile.documents),
        website=profile.website or "unknown",
        facts="\n".join(map(line, profile.facts)) or "none",
        gaps=", ".join(profile.gaps) or "nothing",
    )


def line(fact: Fact) -> str:
    return f'- {fact.topic}: {fact.value} [{fact.source}] "{fact.quote}"'


def fit(fields: list[tuple[object, str, int]]) -> None:
    """Every (owner, attribute, words) text within the words its place on the page has; the model rewrites the long
    ones, never cut off with '…'."""
    texts = llm.condense([(getattr(owner, name), words) for owner, name, words in fields])
    for (owner, name, _), text in zip(fields, texts):
        setattr(owner, name, text)
