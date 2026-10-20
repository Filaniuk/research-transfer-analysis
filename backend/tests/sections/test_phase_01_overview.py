from report_generator.retrieval.schemas import Document, Page
from report_generator.sections.phase_01_overview import service
from report_generator.sections.phase_01_overview.schemas import Institution, Kpi, Overview, Person

DOCUMENTS = [Document(name="antrag.pdf", pages=[Page(number=1, text="Projekt ISOLDE mit 40 Partnern")])]
CORDIS = "https://cordis.europa.eu/project/isolde"
STAFF = "https://hm.edu/ada"
LINKEDIN = "https://www.linkedin.com/in/ada"
COMPANY = "https://www.linkedin.com/company/infineon"


def test_overview_keeps_only_clean_values_found_in_documents_or_search_results(monkeypatch):
    def research(task, schema, max_searches=3):
        if schema is Overview:
            assert "Projekt ISOLDE mit 40 Partnern" in task
            overview = Overview(
                period="05/2023 - 04/2026",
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
            assert max_searches == 2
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
            assert max_searches == 1
            return schema(email="info@infineon.com", linkedin=COMPANY), {COMPANY: {"content": "Infineon on LinkedIn"}}
        post = "https://www.linkedin.com/posts/bob-activity-1"
        return schema(email="bob@hm.edu", linkedin=post), {post: {"content": "Bob posted"}}

    monkeypatch.setattr(service.web, "research", research)

    overview = service.build(DOCUMENTS)

    assert [kpi.label for kpi in overview.kpis] == ["Partner", "Budget", "Länder"]
    assert overview.period == "05/2023 – 04/2026"
    assert overview.subtitle == "Das Projekt entwickelt sichere RISC-V-Systeme für die …"
    ada, bob = overview.leads
    assert (ada.institution, ada.position, ada.email, ada.linkedin) == (
        "Hochschule München",
        "Professorin",
        "ada@hm.edu",
        LINKEDIN,
    )
    assert (bob.institution, bob.email, bob.linkedin) == (None, None, None)
    [infineon] = overview.institutions
    assert infineon.description == "Koordinator des Konsortiums, Halbleiter aus"
    assert (infineon.email, infineon.linkedin) == (None, COMPANY)
