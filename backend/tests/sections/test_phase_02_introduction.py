import pytest

from report_generator.context.schemas import Context
from report_generator.evidence.service import plain
from report_generator.report.schemas import Report
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections import utils
from report_generator.sections.phase_00_profile.schemas import Fact, Profile
from report_generator.sections.phase_01_overview.schemas import Kpi, Overview, Person
from report_generator.sections.phase_02_introduction import service
from report_generator.sections.phase_02_introduction import utils as phase_utils
from report_generator.sections.phase_02_introduction.schemas import (
    Beneficiary,
    Introduction,
    Item,
    Listing,
    Logic,
    Output,
    Paper,
    Results,
    Stakeholders,
    Step,
    Term,
    Verdict,
    Verdicts,
)

DOCUMENTS = [Document(name="antrag.pdf", pages=[Page(number=1, text="DARE stärkt Europas Autonomie ab 2024")])]
OVERVIEW = Overview(
    title="DARE",
    subtitle="RISC-V für Supercomputing",
    period="03/2024 – 02/2030",
    kpis=[Kpi(label="Partner", value="38")],
    leads=[Person(name="Prof. Dr. Ada Lovelace")],
    researchers=[Person(name="Bob Stone")],
)
ENDED = OVERVIEW.model_copy(update={"period": "01/2023 – 06/2026"})
REPO = "https://github.com/dare-riscv/cores"
LOGIC = Logic(problem="P", approach="A", goal="Z")
FACT = Fact(
    topic="outputs",
    value="WayMoCo",
    source="https://dare-riscv.eu",
    quote="WayMoCo erschien 2025. RissNet ist unsere Software.",
)
PROFILE = Profile(website="https://dare-riscv.eu", facts=[FACT])
CONTEXT = Context(id="c1", title="DARE", files=[], documents=DOCUMENTS)


@pytest.fixture(autouse=True)
def condense(monkeypatch):
    """Offline stand-in for the model's rewrite: the first words that fit; any other model call fails unless a test
    fakes it."""

    def offline(*_, **__):
        raise AssertionError("unexpected model call")

    monkeypatch.setattr(utils.llm, "condense", lambda texts: [" ".join(text.split()[:words]) for text, words in texts])
    monkeypatch.setattr(utils.llm, "complete", offline)


def judge(monkeypatch, verdicts: list[Verdict]) -> list[str]:
    """The page check answers with verdicts; returns the tasks it was given."""
    tasks = []

    def complete(messages, schema, **_):
        assert schema is Verdicts
        tasks.append(messages[0]["content"])
        return Verdicts(verdicts=verdicts)

    monkeypatch.setattr(service.llm, "complete", complete)
    return tasks


def serve(monkeypatch, pages: dict[str, str]) -> list[str]:
    """Reading a page returns its text, or nothing if it is not in pages; returns the addresses read."""
    read = []

    def extract(url):
        read.append(url)
        return pages.get(url, "")

    monkeypatch.setattr(service.web, "extract", extract)
    return read


def own(number: int) -> Verdict:
    return Verdict(number=number, own_page=True, by_others=False, reason="")


def test_a_technology_that_names_one_of_the_projects_results_is_dropped():
    step = Step(title="Testen", text="Test.", technologies=["VR-based simulation environment", "CARLA", "LiDAR"])
    material = plain(" ".join(step.technologies))

    phase_utils.named_once([step], material, ["VR-Simulation", "DeepUrban: Aerial Imagery"])

    assert step.technologies == ["CARLA", "LiDAR"]


def test_introduction_is_cut_to_the_short_values_the_page_needs(monkeypatch):
    budgets = {}
    technologies = ["Vektorkerne", "Chiplets", "Kameras", "RTX 3090 GPU", "DARE Cores", "RTL", "FPGA board", "Linux"]

    def research(task, schema, *budget):
        budgets[schema] = budget
        assert "DARE stärkt Europas Autonomie" in task
        assert "duration 03/2024 – 02/2030" in task
        assert "# Project fact sheet\nDocuments:" in task
        if schema is Results:
            assert "Team of the host institution: Prof. Dr. Ada Lovelace, Bob Stone" in task
            seen = {
                REPO: {"content": "Vektorkerne, Chiplets, Kameras, RTX 3090 GPU, DARE Cores, RTL, FPGA board und Linux"}
            }
            board = Item(kind="prototypes", name="FPGA prototype", year="2025")
            return Results(items=[Item(kind="software", name="DARE Cores", url=REPO, year="2025"), board]), seen
        assert "Partner 38" in task
        assert "present tense" in task
        introduction = Introduction(
            summary="DARE baut europäische Prozessoren.",
            logic=Logic(
                problem="Europa hängt bei Hochleistungsprozessoren von außereuropäischen Anbietern ab und will das "
                "möglichst schnell ändern",
                approach="Eigene Kerne",
                goal="Autonomie",
            ),
            status="Die Dokumente nennen bisher keine Ergebnisse, nur Pläne. [https://dare-riscv.eu/plan]",
            steps=[
                Step(title="Eigene Prozessoren entwerfen und bauen", text="Entwurf.", technologies=technologies)
                for _ in range(7)
            ],
            stakeholders=Stakeholders(
                organizations=Beneficiary(
                    group="Rechenzentren",
                    benefits=[
                        "Sie betreiben eigene Prozessoren ohne jede Abhängigkeit von großen Anbietern außerhalb von "
                        "Europa und Asien",
                        "Weniger Lizenzkosten",
                        "Mehr Auswahl",
                        "Kürzere Wege",
                        "Neue Stellen",
                    ],
                ),
                government=Beneficiary(group="Ministerien", benefits=["Unabhängige Rechenzentren"]),
                people=Beneficiary(group="Forschende", benefits=["Offene Werkzeuge"]),
            ),
            glossary=[
                Term(
                    term="Chiplets",
                    explanation="Kleine Chip-Bausteine, die wie Lego zu einem großen Prozessor kombiniert werden und zusammenarbeiten",
                ),
                Term(term="RISC-V", explanation="Offener Bauplan für Prozessoren"),
            ],
        )
        return introduction, {}

    monkeypatch.setattr(service.web, "research", research)
    serve(monkeypatch, {REPO: "DARE Cores von Ada Lovelace"})
    judge(monkeypatch, [own(1)])

    introduction = service.build(CONTEXT, Report(overview=OVERVIEW, profile=PROFILE))

    assert budgets == {Introduction: (10, 8), Results: (30, 8, 4)}
    fields = Introduction.model_json_schema()["properties"]
    assert "outputs" not in fields
    assert "beneficiaries" not in fields
    assert "stakeholders" in fields
    assert introduction.logic.problem.endswith("ab und will das möglichst")
    assert introduction.status == "Die Dokumente nennen bisher keine Ergebnisse, nur Pläne."
    [chiplets] = introduction.glossary
    assert (chiplets.term, chiplets.explanation) == (
        "Chiplets",
        "Kleine Chip-Bausteine, die wie Lego zu einem großen Prozessor kombiniert werden und",
    )
    assert len(introduction.steps) == 6
    assert introduction.steps[0].title == "Eigene Prozessoren entwerfen und"
    first, second, *rest = (step.technologies for step in introduction.steps)
    assert (first, second, rest) == (["Vektorkerne", "Chiplets", "RTL", "Linux"], [], [[]] * 4)
    assert [(output.kind, [(item.name, item.url) for item in output.items]) for output in introduction.outputs] == [
        ("software", [("DARE Cores", REPO)]),
        ("prototypes", [("FPGA", None)]),
    ]
    assert [(it.kind, it.group) for it in introduction.beneficiaries] == [
        ("government", "Ministerien"),
        ("organizations", "Rechenzentren"),
        ("people", "Forschende"),
    ]
    assert introduction.beneficiaries[1].benefits[1:] == ["Weniger Lizenzkosten", "Mehr Auswahl", "Kürzere Wege"]
    assert introduction.beneficiaries[1].benefits[0].endswith("von großen Anbietern")


def test_an_ended_project_is_described_in_the_past_tense(monkeypatch):
    tasks = {}

    def research(task, schema, *budget):
        tasks[schema] = task
        return (Results() if schema is Results else Introduction(summary="S", logic=LOGIC, status="S")), {}

    monkeypatch.setattr(service.web, "research", research)

    service.build(CONTEXT, Report(overview=ENDED, profile=PROFILE))

    assert "past tense" in tasks[Introduction]


def test_a_result_links_only_to_a_readable_page_that_is_its_own(monkeypatch):
    report, other, repo = "https://oa.tib.eu/report", "https://lab.example/news", "https://github.com/lab/habit"
    gone, nuscenes, code = (
        "https://lab.example/gone",
        "https://nuscenes.org",
        "https://github.com/lab/DeepUrban_TrajData",
    )
    items = [
        Item(kind="datasets", name="DeepUrban", url=report, year="2024"),
        Item(kind="datasets", name="BikeActions", url=report, year="2025"),
        Item(kind="datasets", name="WayMoCo", url=other, year="2025"),
        Item(kind="datasets", name="HABIT", url=repo, year="2025"),
        Item(kind="software", name="HABIT", url=repo, year="2025"),
        Item(kind="datasets", name="nuScenes", url=nuscenes, year="2024"),
        Item(kind="prototypes", name="FUSE-Bike", url=gone, year="2025"),
        Item(kind="software", name="DeepUrban TrajData", url=code + "&language=en", year="2024"),
    ]
    pages = {
        report: "Schlussbericht: DeepUrban und BikeActions",
        other: "Neuigkeiten aus dem Labor",
        repo: "HABIT benchmark, code and data",
        code: "Intelligent-Vehicles-Lab-HM/DeepUrban_TrajData: an extension of trajdata",
    }
    serve(monkeypatch, pages)
    seen = {nuscenes: {"url": nuscenes, "title": "nuScenes", "content": "nuScenes by Motional"}}
    tasks = judge(
        monkeypatch,
        [
            own(1),
            Verdict(number=2, own_page=True, by_others=True, reason="made by Motional"),
            Verdict(number=3, own_page=False, by_others=False, reason="a list of projects"),
        ],
    )
    material = "DeepUrban BikeActions WayMoCo HABIT nuScenes FUSE-Bike TrajData"

    outputs = service.verified(items, material, ENDED, seen)

    assert [(output.kind, [(item.name, item.url) for item in output.items]) for output in outputs] == [
        ("datasets", [("DeepUrban", None), ("BikeActions", None), ("WayMoCo", None), ("HABIT", None)]),
        ("software", [("HABIT", repo), ("DeepUrban TrajData", None)]),
        ("prototypes", [("FUSE-Bike", None)]),
    ]
    [task] = tasks
    assert "1. software: HABIT" in task
    assert "2. datasets: nuScenes" in task
    assert "DeepUrban und BikeActions" not in task


def test_a_linked_result_is_described_as_its_page_shows_it(monkeypatch):
    page, other = "https://lab.example/deepurban", "https://lab.example/fuse"
    items = [
        Item(kind="datasets", name="DeepUrban", about="hochmodell für dichte Daten", url=page, year="2024"),
        Item(kind="prototypes", name="FUSE", about="Sensorfahrrad", url=other, year="2025"),
        Item(kind="prototypes", name="AVA", about="Forschungsfahrzeug", year="2025"),
    ]
    serve(monkeypatch, {page: "DeepUrban: drone recordings of intersections", other: "FUSE bike"})
    described = own(1).model_copy(update={"about": "Drohnendaten von Kreuzungen für die Vorhersage"})
    judge(monkeypatch, [described, own(2)])

    outputs = service.verified(items, "DeepUrban FUSE AVA", ENDED)

    assert [(item.name, item.about) for output in outputs for item in output.items] == [
        ("DeepUrban", "Drohnendaten von Kreuzungen für die Vorhersage"),
        ("FUSE", "Sensorfahrrad"),
        ("AVA", "Forschungsfahrzeug"),
    ]


def test_a_description_that_names_the_result_stays_unless_it_says_nothing_more():
    items = [
        Item(kind="software", name="HABIT", about="HABIT-Code für Fußgänger in CARLA", year="2025"),
        Item(kind="datasets", name="HABIT", about="HABIT Datensatz", year="2025"),
    ]

    outputs = service.verified(items, "HABIT", ENDED)

    assert [(output.kind, output.items[0].about) for output in outputs] == [
        ("datasets", ""),
        ("software", "HABIT-Code für Fußgänger in CARLA"),
    ]


def test_a_failed_link_is_replaced_by_a_search_result_titled_like_the_result(monkeypatch):
    report, page, paper = "https://oa.tib.eu/report", "https://lab.example/deepurban", "https://arxiv.org/abs/9"
    repo, bike = "https://github.com/lab/habit", "https://arxiv.org/abs/7"
    items = [
        Item(kind="datasets", name="DeepUrban", about="Drohnendaten von Kreuzungen", url=report, year="2024"),
        Item(kind="datasets", name="BikeActions", about="BikeActions Datensatz", url=bike, year="2026"),
        Item(kind="datasets", name="HABIT", url=repo, year="2025"),
        Item(kind="software", name="HABIT benchmark code", url=repo, year="2025"),
        Item(kind="publications", name="BikeActions: An Open Platform", url="https://arxiv.org/pdf/7", year="2026"),
    ]
    seen = {
        paper: {"title": "DeepUrban: a paper", "content": "DeepUrban paper"},
        page: {"title": "DeepUrban – Intelligent Vehicles Lab", "content": "short"},
    }
    pages = {
        report: "Schlussbericht",
        page: "DeepUrban: drone recordings",
        repo: "HABIT code",
        bike: "BikeActions: An Open Platform. Bob Stone",
    }
    read = serve(monkeypatch, pages)
    judge(monkeypatch, [own(1), own(2), own(3)])

    outputs = service.verified(items, "DeepUrban BikeActions HABIT", ENDED, seen)

    assert [(output.kind, [(it.name, it.about, it.url) for it in output.items]) for output in outputs] == [
        ("publications", [("BikeActions: An Open Platform", "", bike)]),
        (
            "datasets",
            [("DeepUrban", "Drohnendaten von Kreuzungen", page), ("BikeActions", "", None), ("HABIT", "", None)],
        ),
        ("software", [("HABIT", "", repo)]),
    ]
    assert sorted(read) == sorted([report, repo, bike, page])


def test_the_projects_publication_lists_are_read_in_full_in_parts(monkeypatch):
    listing, lab, news = (
        "https://project.example/publications/scientific-publications",
        "https://lab.example/publikationen",
        "https://project.example/news",
    )
    seen = {url: {"title": url, "content": "snippet"} for url in (listing, lab, news)}
    lab_list = "Lab papers\n" + "An entry of the lab\n" * 600
    read = serve(monkeypatch, {listing: "DARE: SpaceDrive [more](https://arxiv.org/pdf/2)", lab: lab_list})
    tasks = []

    def complete(messages, schema, **_):
        assert schema is Listing
        tasks.append(messages[0]["content"])
        found = "SpaceDrive [more](https://arxiv.org/pdf/2)" in messages[0]["content"]
        return Listing(papers=[Paper(title="SpaceDrive", url="https://arxiv.org/pdf/2", year="2026")] if found else [])

    monkeypatch.setattr(service.llm, "complete", complete)

    found, lists = service.listed_publications(seen, "DARE")

    assert sorted(read) == sorted(lists) == [lab, listing]
    assert len(tasks) == 3
    assert [(item.kind, item.name, item.url, item.year) for item in found] == [
        ("publications", "SpaceDrive", "https://arxiv.org/pdf/2", "2026")
    ]


def test_the_results_explain_their_own_names_in_the_glossary(monkeypatch):
    def complete(*_, **__):
        raise AssertionError("no model call for a term a result explains")

    monkeypatch.setattr(service.llm, "complete", complete)
    monkeypatch.setattr(utils.llm, "complete", complete)
    vex = Item(kind="prototypes", name="VEX", about="Vektorrecheneinheit für Supercomputer")
    introduction = Introduction(
        summary="S", logic=LOGIC, status="VEX läuft.", outputs=[Output(kind="prototypes", items=[vex])]
    )

    [term] = service.tidy(introduction, "VEX").glossary

    assert (term.term, term.explanation) == ("VEX", "Vektorrecheneinheit für Supercomputer")


def test_a_result_counts_when_all_words_of_its_name_appear_in_the_sources():
    items = [
        Item(kind="datasets", name="BikeActions dataset", year="2026"),
        Item(kind="datasets", name="Phantom dataset", year="2026"),
    ]

    [datasets] = service.verified(items, "BikeActions: a dataset of cyclists", ENDED)

    assert [item.name for item in datasets.items] == ["BikeActions"]


def test_results_are_read_once_and_shown_without_words_for_their_kind(monkeypatch):
    url = "https://github.com/lab/habit"
    items = [
        Item(kind="software", name="HABIT benchmark code", url=url, year="2025"),
        Item(kind="software", name="HABIT benchmark code", url=url, year="2025"),
        Item(kind="prototypes", name="AVA research vehicle", year="2025"),
        Item(kind="awards", name="Best Paper Award HCII 2026 (User Interface)", year="2026"),
    ]
    read = serve(monkeypatch, {url: "HABIT code"})
    judge(monkeypatch, [own(1)])

    outputs = service.verified(items, "HABIT AVA Best Paper Award HCII 2026 User Interface", ENDED)

    assert read == [url]
    assert [[item.name for item in output.items] for output in outputs] == [
        ["HABIT"],
        ["AVA"],
        ["Best Paper Award HCII 2026 (User Interface)"],
    ]


def test_a_link_given_to_two_results_stays_with_the_one_its_page_names(monkeypatch):
    masar, seen_page = "https://arxiv.org/abs/2602", "https://arxiv.org/html/2601v1"
    papers = [
        Item(kind="publications", name="DeepUrban: Aerial Imagery", url=masar, year="2026"),
        Item(kind="publications", name="MASAR: Synergy Refinement", url=masar, year="2026"),
    ]
    seen = {seen_page: {"title": "DeepUrban: Aerial Imagery", "content": "x"}}
    serve(
        monkeypatch,
        {
            masar: "MASAR: Synergy Refinement. Bob Stone",
            "https://arxiv.org/abs/2601v1": "DeepUrban: Aerial Imagery. Bob Stone",
        },
    )
    judge(monkeypatch, [own(1), own(2)])

    [publications] = service.verified(papers, "DeepUrban MASAR", ENDED, seen)

    assert sorted((item.name, item.url) for item in publications.items) == [
        ("DeepUrban: Aerial Imagery", "https://arxiv.org/abs/2601v1"),
        ("MASAR: Synergy Refinement", masar),
    ]


def test_an_ar5iv_page_is_linked_at_its_arxiv_abstract():
    assert phase_utils.address("https://ar5iv.labs.arxiv.org/html/1803.10892") == "https://arxiv.org/abs/1803.10892"


def test_a_link_glued_onto_another_address_is_read_at_its_own(monkeypatch):
    own_page = "https://leopard.example/receive/77057"
    read = serve(monkeypatch, {own_page: "Seating and motion sickness. Bob Stone"})
    judge(monkeypatch, [own(1)])
    paper = Item(kind="publications", name="Seating and motion sickness", url="https://dare.example//" + own_page)

    [publications] = service.verified([paper], paper.name, OVERVIEW.model_copy(update={"period": None}))

    assert read == [own_page]
    assert publications.items[0].url == own_page


def test_a_short_name_counts_only_as_a_whole_word():
    items = [Item(kind="prototypes", name="AVA", year="2025"), Item(kind="prototypes", name="FUSE", year="2025")]

    [prototypes] = service.verified(items, "Data available on request; the FUSE-Bike", ENDED)

    assert [item.name for item in prototypes.items] == ["FUSE"]


def test_publications_need_their_own_page_and_the_team_or_the_projects_list_behind_them(monkeypatch):
    walk, habit, drive, other = (
        "https://arxiv.org/abs/1",
        "https://lab.example/gone",
        "https://arxiv.org/abs/2",
        "https://arxiv.org/abs/3",
    )
    papers = [
        Item(kind="publications", name="Walk‑the‑Talk: LLM driven pedestrian motion generation", url=walk, year="2024"),
        Item(kind="publications", name="HABIT: Human Action Benchmark", url=habit, year="2025"),
        Item(kind="publications", name="SpaceDrive: Spatial Awareness", url=drive, year="2026"),
        Item(kind="publications", name="Unrelated Survey", url=other, year="2026"),
        Item(kind="publications", name="BikeActions: An Open Platform", year="2026"),
    ]
    serve(
        monkeypatch,
        {
            walk: "Walk-the-Talk: LLM driven pedestrian motion generation. Bob Stone, Ada B. Lovelace",
            drive: "SpaceDrive: Spatial Awareness. P. Li, Mercedes-Benz AG",
            other: "Unrelated Survey. C. Doe",
        },
    )
    listing = {"https://dare.example/publications": {"content": "DARE publications: SpaceDrive: Spatial Awareness"}}
    judge(monkeypatch, [own(1), own(2), own(3)])
    material = " ".join(item.name for item in papers)

    [publications] = service.verified(papers, material, ENDED, listing)

    assert [(item.name, item.url) for item in publications.items] == [
        (papers[2].name, drive),
        (papers[0].name, walk),
    ]


def test_results_are_capped_per_kind_keeping_the_newest_publications(monkeypatch):
    papers = [
        Item(kind="publications", name=f"Paper {n:02}", url=f"https://arxiv.org/{n:02}", year="2025") for n in range(14)
    ]
    serve(monkeypatch, {item.url: f"{item.name} by Bob Stone" for item in papers})
    judge(monkeypatch, [own(number) for number in range(1, 15)])
    papers[13].year = "2026"

    [publications] = service.verified(papers, " ".join(item.name for item in papers), ENDED)

    assert [item.name for item in publications.items] == ["Paper 13", *(f"Paper {n:02}" for n in range(11))]


def test_at_most_20_pages_of_a_kind_are_read_and_checked_in_batches_of_15(monkeypatch):
    sets = [
        Item(kind="datasets", name=f"Set {n:02}", url=f"https://data.example/{n:02}", year="2025") for n in range(25)
    ]
    read = serve(monkeypatch, {item.url: item.name for item in sets})
    tasks = judge(monkeypatch, [own(number) for number in range(1, 16)])

    [datasets] = service.verified(sets, " ".join(item.name for item in sets), OVERVIEW)

    assert sorted(read) == [item.url for item in sets[:20]]
    assert [task.count("datasets: Set") for task in tasks] == [15, 5]
    assert len(datasets.items) == 12


def test_planned_and_earlier_results_are_dropped_once_the_project_has_ended():
    items = [
        Item(kind="prototypes", name="Chip", planned=True),
        Item(kind="datasets", name="Old Set", year="2020"),
        Item(kind="datasets", name="New Set", year="2024"),
        Item(kind="prototypes", name="Board", planned=True),
    ]

    ended = service.verified(items, "Chip Old Set New Set Board", ENDED)
    running = service.verified(items, "Chip Old Set New Set Board", OVERVIEW.model_copy(update={"period": None}))

    assert [(output.kind, output.planned, len(output.items)) for output in ended] == [("datasets", False, 1)]
    assert [(output.kind, output.planned, len(output.items)) for output in running] == [
        ("datasets", False, 2),
        ("prototypes", True, 2),
    ]
    assert running[1] == Output(kind="prototypes", planned=True, items=[items[0], items[3]])
