from report_generator.evidence.service import separate_pages
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections import utils
from report_generator.sections.phase_00_profile.schemas import Source as DocumentSource

LIMITS = Page(number=1, text="Grenzen des Prototyps: Fehler bei Nässe.")
THANKS = Page(number=2, text="Danksagung.")
COSTS = Page(number=3, text="Weitere Grenzen: die Kosten der Sensoren.")
REPORT = Document(name="bericht.pdf", pages=[LIMITS, THANKS, COSTS])
WEBSITE = Document(name="https://project.example", pages=[Page(number=1, text="Die Projektseite stellt das Team vor.")])


def test_the_reading_has_to_say_of_each_document_whether_it_is_the_projects_own():
    assert "own" in DocumentSource.model_json_schema()["required"]
    assert DocumentSource.model_validate({"name": "a", "kind": "report", "about": "b"}).own


def test_documents_that_fit_the_budget_are_sent_as_they_are():
    assert utils.within_budget([REPORT, WEBSITE], "Grenzen Fehler") == separate_pages([REPORT, WEBSITE])


def test_documents_over_the_budget_keep_the_web_pages_and_the_pages_on_the_topic_in_their_order():
    expected = separate_pages([REPORT.model_copy(update={"pages": [LIMITS, COSTS]}), WEBSITE])

    assert utils.within_budget([REPORT, WEBSITE], "Grenze Fehler", chars=len(expected)) == expected
