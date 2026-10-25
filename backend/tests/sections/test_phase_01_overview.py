import pytest

from report_generator.context.schemas import Context
from report_generator.report.schemas import Report
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections import utils
from report_generator.sections.phase_00_profile.schemas import Fact, Profile
from report_generator.sections.phase_01_overview import service
from report_generator.sections.phase_01_overview.schemas import Institution, Kpi, Overview, Person

DOCUMENTS = [Document(name="antrag.pdf", pages=[Page(number=1, text="Projekt ISOLDE mit 40 Partnern")])]
CORDIS = "https://cordis.europa.eu/project/isolde"
STAFF = "https://hm.edu/ada"
LINKEDIN = "https://www.linkedin.com/in/ada"
IMPRINT = "https://www.infineon.com/imprint"
PERIOD = Fact(topic="period", value="01.05.2023 - 30.04.2026", source=CORDIS, quote="05/2023 to 04/2026")
PROFILE = Profile(website="https://isolde-project.eu", facts=[PERIOD])
BOB = "https://hm.edu/kontakte_de/contact_detail_1241.de.html"


@pytest.fixture(autouse=True)
def condense(monkeypatch):
    """Offline stand-in for the model's rewrite: the first words that fit."""
    monkeypatch.setattr(utils.llm, "condense", lambda texts: [" ".join(text.split()[:words]) for text, words in texts])


def test_overview_keeps_only_clean_values_found_in_documents_or_search_results(monkeypatch):
    def research(task, schema, max_searches):
        if schema is Overview:
            assert "Projekt ISOLDE mit 40 Partnern" in task
            assert "Project page: https://isolde-project.eu" in task
            overview = Overview(
                period=None,
                title="ISOLDE",
                subtitle="Das Projekt entwickelt sichere RISC-V-Systeme für die Industrie, um Europas Autonomie zu stärken.",
                kpis=[
                    Kpi(label="Partner", value="40", source="antrag.pdf, S. 1"),
                    Kpi(label="Budget", value="38.7 Mio. Euro", source=f"CORDIS, {CORDIS}/."),
                    Kpi(label="Patente", value="12", source="Silicon Labs, https://invented.example/isolde"),
                    Kpi(label="Laufzeit", value="1/05/23 → 30/04/26", source="antrag.pdf, S. 1"),
                    Kpi(label="Status", value="Finished", source="antrag.pdf, S. 1"),
                ],
                leads=[Person(name="Prof. Ada"), Person(name="Prof. Bob")],
                institutions=[
                    Institution(name="Infineon", description="Koordinator des Konsortiums, Halbleiter aus Neubiberg")
                ],
            )
            return overview, {CORDIS: {"content": "EU contribution 38,7 Mio., 05/2023 to 04/2026"}}
        if schema is service.Kpis:
            assert max_searches == 3
            more = [
                Kpi(label="Länder", value="13"),
                Kpi(label="Erfindungen", value="99"),
                Kpi(label="partner", value="40"),
            ]
            return schema(kpis=more), {"https://eurohpc.eu/dare": {"content": "Partner aus 13 Ländern"}}
        if "Prof. Ada" in task:
            seen = {STAFF: {"content": "Kontakt: ada@hm.edu"}, LINKEDIN: {"content": "Ada – Professorin, HM"}}
            found = schema(
                institution="Hochschule München", position="Professorin", email="ada@hm.edu", linkedin=LINKEDIN
            )
            return found, seen
        if "Infineon" in task:
            assert max_searches == 3
            assert "LinkedIn" not in task
            return schema(email="info@infineon.com"), {IMPRINT: {"content": "Kontakt: info@infineon.com"}}
        post = "https://www.linkedin.com/posts/bob-activity-1"
        found = schema(email="bob@hm.edu", linkedin=post, page=BOB)
        return found, {post: {"content": "Bob posted"}, BOB: {"content": "Prof. Bob, Hochschule München"}}

    monkeypatch.setattr(service.web, "research", research)

    context = Context(id="c1", title="ISOLDE", files=[], documents=DOCUMENTS)
    overview = service.build(context, Report(profile=PROFILE))

    assert [kpi.label for kpi in overview.kpis] == ["Partner", "Budget", "Länder"]
    assert overview.period == "05/2023 – 04/2026"
    assert overview.subtitle == "Das Projekt entwickelt sichere RISC-V-Systeme für die"
    assert overview.website == "https://isolde-project.eu"
    ada, bob = overview.leads
    assert (ada.institution, ada.position, ada.email, ada.linkedin) == (
        "Hochschule München",
        "Professorin",
        "ada@hm.edu",
        LINKEDIN,
    )
    assert (bob.institution, bob.email, bob.linkedin, bob.page) == (None, None, None, BOB)
    [infineon] = overview.institutions
    assert infineon.description == "Koordinator des Konsortiums, Halbleiter aus"
    assert infineon.email == "info@infineon.com"
