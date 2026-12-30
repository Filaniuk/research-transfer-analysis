import threading

import pytest

from report_generator.context.schemas import Context
from report_generator.retrieval.schemas import Document, Page, Visual
from report_generator.sections import utils
from report_generator.sections.phase_00_profile.schemas import Profile
from report_generator.sections.phase_00_profile.schemas import Source as DocumentSource
from report_generator.sections.schemas import Term
from report_generator.sections.service import glossary
from report_generator.sections.utils import separate_pages

LIMITS = Page(number=1, text="Grenzen des Prototyps: Fehler bei Nässe.")
THANKS = Page(number=2, text="Danksagung.")
COSTS = Page(number=3, text="Weitere Grenzen: die Kosten der Sensoren.")
REPORT = Document(name="bericht.pdf", pages=[LIMITS, THANKS, COSTS])
WEBSITE = Document(name="https://project.example", pages=[Page(number=1, text="Die Projektseite stellt das Team vor.")])


CANVAS = Document(name="canvas_rival.pdf", pages=[Page(number=1, text="Der Wettbewerber verkauft Kerne.")])
OWN_CONTEXT = Context(id="c", title="MUSTER", files=[], project_url=WEBSITE.name, documents=[REPORT, CANVAS, WEBSITE])


def test_an_everyday_abbreviation_is_not_explained():
    assert glossary([Term(term="TU", explanation="Technische Universität")], "Die TU Berlin rechnet.") == []


def test_own_documents_leave_out_the_ones_the_profile_marks_as_background():
    profile = Profile(
        documents=[
            DocumentSource(name="bericht.pdf", kind="report", about="a", own=True),
            DocumentSource(name=" Canvas_Rival.pdf", kind="other", about="b", own=False),
            DocumentSource(name=WEBSITE.name, kind="website", about="c", own=False),
        ]
    )

    assert utils.own_documents(OWN_CONTEXT, profile) == [REPORT, WEBSITE]


def test_a_document_the_profile_does_not_list_is_background_and_its_name_counts_without_punctuation():
    profile = Profile(documents=[DocumentSource(name="Bericht pdf", kind="report", about="a", own=True)])

    assert utils.own_documents(OWN_CONTEXT, profile) == [REPORT, WEBSITE]


def test_the_project_page_alone_is_own_when_no_other_document_is():
    profile = Profile(documents=[DocumentSource(name=CANVAS.name, kind="other", about="b", own=False)])

    assert utils.own_documents(OWN_CONTEXT, profile) == [WEBSITE]


def test_the_project_page_alone_is_own_when_the_profile_lists_no_document():
    assert utils.own_documents(OWN_CONTEXT, Profile()) == [WEBSITE]


def test_the_reading_has_to_say_of_each_document_whether_it_is_the_projects_own():
    assert "own" in DocumentSource.model_json_schema()["required"]
    assert DocumentSource.model_validate({"name": "a", "kind": "report", "about": "b"}).own


def test_own_documents_are_all_documents_without_a_profile_or_when_all_are_marked_as_background():
    background = [DocumentSource(name=it.name, kind="other", about="x", own=False) for it in [REPORT, CANVAS]]
    without_page = OWN_CONTEXT.model_copy(update={"project_url": None, "documents": [REPORT, CANVAS]})

    assert utils.own_documents(OWN_CONTEXT, None) == [REPORT, CANVAS, WEBSITE]
    assert utils.own_documents(without_page, Profile(documents=background)) == [REPORT, CANVAS]


def test_separate_pages_names_each_document_and_page_and_puts_visuals_after_the_page_text():
    chart = Visual(kind="chart", title="Funding", lines=["| 2024 | 12 % |"])
    document = Document(
        name="workshop.pdf", pages=[Page(number=1, text=" Kunden "), Page(number=2, text="", visuals=[chart])]
    )

    assert separate_pages([document]) == (
        "# Document: workshop.pdf\n\n[page 1]\nKunden\n\n[page 2]\n\nVisual (chart): Funding\n| 2024 | 12 % |"
    )


def test_documents_that_fit_the_budget_are_sent_as_they_are():
    assert utils.within_budget([REPORT, WEBSITE], "Grenzen Fehler") == separate_pages([REPORT, WEBSITE])


def test_documents_over_the_budget_keep_the_web_pages_and_the_pages_on_the_topic_in_their_order():
    expected = separate_pages([REPORT.model_copy(update={"pages": [LIMITS, COSTS]}), WEBSITE])

    assert utils.within_budget([REPORT, WEBSITE], "Grenze Fehler", chars=len(expected)) == expected


@pytest.mark.parametrize(
    ("written", "address"),
    [
        ("https://ar5iv.labs.arxiv.org/html/1803.10892", "https://arxiv.org/abs/1803.10892"),
        ("https://dare.example//https://leopard.example/receive/77057", "https://leopard.example/receive/77057"),
        ("none", None),
        (" null ", None),
    ],
)
def test_an_address_is_read_as_meant_and_a_placeholder_is_none(written, address):
    assert utils.address(written) == address


def test_items_are_worked_on_at_the_same_time_and_answered_in_their_order():
    meeting = threading.Barrier(3, timeout=2)

    assert utils.in_parallel(lambda n: meeting.wait() * 0 + n, [3, 1, 2]) == [3, 1, 2]
