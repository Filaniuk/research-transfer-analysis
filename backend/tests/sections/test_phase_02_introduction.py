import pytest

from report_generator.context.schemas import Context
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
    Owned,
    Paper,
    Results,
    Stakeholders,
    State,
    Step,
    Verdict,
    Verdicts,
)
from report_generator.sections.schemas import Term
from report_generator.sections.utils import plain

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
    """Offline stand-ins for the model calls."""

    def offline(messages, schema, **_):
        if schema is Verdicts:
            return Verdicts()
        raise AssertionError("unexpected model call")

    monkeypatch.setattr(
        service.llm, "condense", lambda texts: [" ".join(text.split()[:words]) for text, words in texts]
    )
    monkeypatch.setattr(service.llm, "complete", offline)
    monkeypatch.setattr(service.web, "gather", lambda queries, results: {})
    monkeypatch.setattr(service.web, "opened", lambda url: "")


def judge(monkeypatch, verdicts: list[Verdict], owned: Owned | None = None) -> list[str]:
    """Fakes the page check and the document reading; returns the check's tasks."""
    tasks = []

    def complete(messages, schema, **_):
        if schema is Owned:
            return owned or Owned()
        if schema is State:
            return State(sentences="Erste Kerne sind veröffentlicht. [https://dare-riscv.eu/plan]")
        assert schema is Verdicts
        tasks.append(messages[0]["content"])
        return Verdicts(verdicts=verdicts)

    monkeypatch.setattr(service.llm, "complete", complete)
    return tasks


def serve(monkeypatch, pages: dict[str, str]) -> list[str]:
    """Fakes page reads; returns the addresses read."""
    read = []

    def extract(url):
        read.append(url)
        return pages.get(url, "")

    monkeypatch.setattr(service.web, "extract", extract)
    return read


def own(number: int) -> Verdict:
    return Verdict(number=number, own_page=True, by_others=False, reason="")


def other_project(number: int) -> Verdict:
    return Verdict(number=number, own_page=False, by_others=False, ours=False, reason="another project's")


def test_a_technology_that_names_one_of_the_projects_results_is_dropped():
    step = Step(title="Testen", text="Test.", technologies=["VR-based simulation environment", "CARLA", "LiDAR"])
    material = plain(" ".join(step.technologies))

    phase_utils.named_once([step], material, ["VR-Simulation", "DeepUrban: Aerial Imagery"])

    assert step.technologies == ["CARLA", "LiDAR"]


def test_introduction_is_cut_to_the_short_values_the_page_needs(monkeypatch):
    budgets = []
    technologies = ["Vektorkerne", "Chiplets", "Kameras", "RTX 3090 GPU", "DARE Cores", "RTL", "FPGA board", "Linux"]

    def research(task, schema, *budget):
        assert "DARE stärkt Europas Autonomie" in task
        assert "duration 03/2024 – 02/2030" in task
        assert "# Project fact sheet\nDocuments:" in task
        if schema is Results:
            assert "Team of the host institution: Prof. Dr. Ada Lovelace, Bob Stone" in task
            focus = "publications" if "looks for publications only" in task else "others"
            budgets.append((focus, budget))
            if focus == "publications":
                return Results(), {}
            seen = {
                REPO: {"content": "Vektorkerne, Chiplets, Kameras, RTX 3090 GPU, DARE Cores, RTL, FPGA board und Linux"}
            }
            board = Item(kind="prototypes", name="FPGA prototype", year="2025")
            return Results(items=[Item(kind="software", name="DARE Cores", url=REPO, year="2025"), board]), seen
        budgets.append(("introduction", budget))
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
    paper = Item(kind="publications", name="DARE stärkt Europas Autonomie", year="2024")
    judge(monkeypatch, [own(1)], Owned(items=[paper]))

    introduction = service.build(CONTEXT, Report(overview=OVERVIEW, profile=PROFILE))

    assert sorted(budgets) == [("introduction", (10, 8)), ("others", (20, 8, 4)), ("publications", (20, 8, 4))]
    fields = Introduction.model_json_schema()["properties"]
    assert "outputs" not in fields
    assert "beneficiaries" not in fields
    assert "stakeholders" in fields
    assert introduction.logic.problem.endswith("ab und will das möglichst")
    assert introduction.status == "Erste Kerne sind veröffentlicht."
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
        ("publications", [("DARE stärkt Europas Autonomie", None)]),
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

    def complete(messages, schema, **_):
        tasks[schema] = messages[0]["content"]
        return Owned() if schema is Owned else State(sentences="S")

    monkeypatch.setattr(service.llm, "complete", complete)

    service.build(CONTEXT, Report(overview=ENDED, profile=PROFILE))

    assert "past tense" in tasks[Introduction]
    assert "past tense" in tasks[State]


def test_the_documents_own_results_keep_only_names_and_links_the_documents_hold():
    documents = (
        "Hybrid Calibration of a Laser Scanner and a Camera. Krefft, L., Hoegner, L., 2025a. A Method for Crack "
        "Detection in Masonry. https://doi.org/10.5194/isprs-annals-X-4-W6-\n2025-113-2025"
    )
    items = [
        Item(kind="publications", name="Hybrid Calibration of a Laser Scanner and a Camera", year="2026"),
        Item(
            kind="publications",
            name="A Method for Crack Detection in Masonry",
            url="https://doi.org/10.5194/isprs-annals-X-4-W6-2025-113-2025",
        ),
        Item(kind="publications", name="Crack Detection in Masonry", url="https://invented.example/paper"),
        Item(kind="publications", name="Invented Survey of Bridges"),
    ]

    kept = phase_utils.written(items, documents)

    assert [(it.name, it.url, it.documented) for it in kept] == [
        ("Hybrid Calibration of a Laser Scanner and a Camera", None, True),
        ("A Method for Crack Detection in Masonry", "https://doi.org/10.5194/isprs-annals-X-4-W6-2025-113-2025", True),
        ("Crack Detection in Masonry", None, True),
    ]


def test_a_link_whose_page_hides_the_title_counts_when_its_search_result_names_the_result(monkeypatch):
    doi, other = "https://doi.org/10.5194/calibration", "https://doi.org/10.1007/unrelated"
    papers = [
        Item(kind="publications", name="Hybrid Calibration of a Laser Scanner", url=doi, year="2026"),
        Item(kind="publications", name="Semantic Segmentation of Damage", url=other, year="2026"),
    ]
    seen = {
        doi: {"title": "Hybrid Calibration of a Laser Scanner", "content": "Bob Stone, Ada Lovelace"},
        other: {"title": "Cookie settings", "content": "Accept all cookies"},
    }
    serve(monkeypatch, {doi: "Accept all cookies", other: "Accept all cookies"})
    judge(monkeypatch, [own(1)])

    [publications] = service.verified(papers, "Bob Stone", OVERVIEW, seen)

    assert [(item.name, item.url) for item in publications.items] == [(papers[0].name, doi)]


def test_the_documents_are_read_twice_and_both_readings_count(monkeypatch):
    readings = iter(
        [
            Owned(items=[Item(kind="publications", name="DARE stärkt Europas Autonomie")]),
            Owned(items=[Item(kind="prototypes", name="DARE Testchip"), Item(kind="publications", name="Erfunden")]),
        ]
    )
    monkeypatch.setattr(service.llm, "complete", lambda messages, schema, **_: next(readings))

    found = service.documented("DARE stärkt Europas Autonomie mit dem DARE Testchip", "Ada", "DARE")

    assert sorted(it.name for it in found) == ["DARE Testchip", "DARE stärkt Europas Autonomie"]


def test_results_without_a_page_are_judged_from_the_passage_that_names_them_and_stay_unless_not_the_projects(
    monkeypatch,
):
    uploaded = Item(kind="publications", name="Hybrid Calibration of a Laser Scanner", year="2026", documented=True)
    searched = Item(kind="publications", name="Unrelated Survey of Bridges", year="2026")
    chip = Item(kind="prototypes", name="Vector Accelerator", year="2026")
    material = f"{uploaded.name}. Project DARE on drug abuse: {searched.name}. DARE builds the {chip.name} chiplet."
    tasks = judge(monkeypatch, [own(1), other_project(2), other_project(3)])

    outputs = service.verified([uploaded, searched, chip], material, OVERVIEW)

    assert [[item.name for item in output.items] for output in outputs] == [[uploaded.name], [chip.name]]
    [task] = tasks
    passage = f"— no page\n{material}"
    assert f"1. prototypes: {chip.name} {passage}" in task
    assert f"3. publications: {searched.name} {passage}" in task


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
        ("datasets", [("DeepUrban", None), ("BikeActions", None), ("WayMoCo", None)]),
        ("software", [("HABIT", repo), ("DeepUrban TrajData", None)]),
        ("prototypes", [("FUSE-Bike", None)]),
    ]
    task = tasks[0]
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
        Item(kind="awards", name="HABIT", about="HABIT-Preis für Fußgänger in CARLA", year="2025"),
        Item(kind="prototypes", name="HABIT", about="HABIT Prototyp", year="2025"),
    ]

    outputs = service.verified(items, "HABIT", ENDED)

    assert [(output.kind, output.items[0].about) for output in outputs] == [
        ("prototypes", ""),
        ("awards", "HABIT-Preis für Fußgänger in CARLA"),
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
    judge(monkeypatch, [own(1), own(2), own(4)])

    outputs = service.verified(items, "DeepUrban BikeActions HABIT", ENDED, seen)

    assert [(output.kind, [(it.name, it.about, it.url) for it in output.items]) for output in outputs] == [
        ("publications", [("BikeActions: An Open Platform", "", bike)]),
        ("datasets", [("DeepUrban", "Drohnendaten von Kreuzungen", page), ("BikeActions", "", None)]),
        ("software", [("HABIT", "", repo)]),
    ]
    assert sorted(read) == sorted([report, repo, bike, page])


def test_a_result_whose_link_is_dead_is_searched_for_once_by_its_name(monkeypatch):
    dead, home, paper = "https://git.example/sim", "https://sim.example/", "https://journal.example/paper"
    title = "Coupling Local and Regional Models"
    items = [
        Item(kind="software", name="CrowdSim", url=dead, year="2025"),
        Item(kind="publications", name=title, year="2025"),
        Item(kind="datasets", name="Geplant", year="2025", planned=True),
    ]
    found = {home: {"title": "CrowdSim – Open Source", "content": "c"}, paper: {"title": title, "content": "c"}}
    asked = []
    serve(monkeypatch, {home: "CrowdSim simulates crowds", paper: title})
    judge(monkeypatch, [own(1), own(3)])
    monkeypatch.setattr(service.web, "gather", lambda queries, results: asked.append(queries) or found)

    outputs = service.verified(items, f"CrowdSim {title} Geplant", OVERVIEW)

    links = {item.name: item.url for output in outputs for item in output.items}
    assert (links["CrowdSim"], links[title]) == (home, paper)
    assert asked == [["CrowdSim software", title]]


def test_the_projects_publication_lists_are_read_in_full_in_parts(monkeypatch):
    listing, lab, news = (
        "https://project.example/publications/scientific-publications",
        "https://lab.example/publikationen",
        "https://project.example/news",
    )
    seen = {url: {"title": url, "content": "snippet on DARE"} for url in (listing, lab, news)}
    lab_list = "Lab papers\n" + "An entry of the lab\n" * 600
    read = serve(monkeypatch, {listing: "DARE: SpaceDrive [more](https://arxiv.org/pdf/2)", lab: lab_list})
    tasks = []

    def complete(messages, schema, **_):
        assert schema is Listing
        tasks.append(messages[0]["content"])
        found = "SpaceDrive [more](https://arxiv.org/pdf/2)" in messages[0]["content"]
        return Listing(papers=[Paper(title="SpaceDrive", url="https://arxiv.org/pdf/2", year="2026")] if found else [])

    monkeypatch.setattr(service.llm, "complete", complete)

    found, _, lists = service.listed_publications(seen, "DARE")

    assert sorted(read) == sorted(lists) == [lab, listing]
    assert len(tasks) == 3
    assert [(item.kind, item.name, item.url, item.year) for item in found] == [
        ("publications", "SpaceDrive", "https://arxiv.org/pdf/2", "2026")
    ]


def test_a_paper_on_a_team_members_page_counts_only_if_its_own_page_credits_the_project(monkeypatch):
    home, tasks = "https://ada.example", []
    read = serve(monkeypatch, {home: "My papers"})
    notes = {
        "Open Cores": "Funded by grant 031L0325A.",
        "Vector Chiplets": "x" * 40_000 + " Supported by DARE.",
        "Fusion Plasma": "We dare to solve it. Funded by grant 031L0999B.",
        "Unreadable": "",
    }
    papers = [Paper(title=name, url=f"https://doi.example/{name}", year="2026") for name in notes]
    monkeypatch.setattr(service.web, "html_page", lambda url: notes[url.rsplit("/", 1)[1]])
    funding = Fact(topic="funding", value="BMFTR 2026", source=home, quote="Förderkennzeichen: 031L0325A, COVID-19")

    def complete(messages, schema, **_):
        tasks.append(messages[0]["content"])
        return Listing(papers=papers)

    monkeypatch.setattr(service.llm, "complete", complete)

    codes = phase_utils.funding_codes([funding])
    found, others, lists = service.listed_publications({}, "DARE", "DARE: open vector cores", [home], codes)

    assert codes == ["031L0325A"]
    assert (read, list(lists), [item.name for item in found]) == ([home], [home], ["Open Cores", "Vector Chiplets"])
    assert "# The project\nDARE: open vector cores" in tasks[0]
    searched = [Item(kind="publications", name=name) for name in ("fusion plasma", "Open Cores")]
    assert phase_utils.tied(searched, "", OVERVIEW, others) == searched[1:]


def test_an_arxiv_paper_is_read_in_full_for_its_funding_note(monkeypatch):
    paper = Item(kind="publications", name="Open Cores", url="https://arxiv.org/abs/2602.11381")
    monkeypatch.setattr(service.web, "html_page", lambda url: "Only the abstract")
    monkeypatch.setattr(
        service.web, "read_pdf", lambda url: "Funded by DARE" if url.endswith("/pdf/2602.11381") else ""
    )

    assert phase_utils.credited([paper], ["DARE"]) == [paper]


def test_a_searched_result_whose_page_names_nobody_of_the_project_is_a_namesakes(monkeypatch):
    pages = {
        "https://github.com/x/dare_sem": "dare_sem: code of DARE-Sem, industrial twins by J. Doe",
        "https://arxiv.org/abs/1": "Vector Cores. Ada Lovelace, J. Doe",
        "https://github.com/lab/isa": "ISA tools of the DARE project",
        "https://github.com/x/big": "A big program",
    }
    monkeypatch.setattr(service.web, "extract_pages", lambda urls: {url: pages[url] for url in urls})
    names = ["dare_sem", "Vector Cores", "ISA", "ownBranch", "CrackSet"]
    items = [Item(kind="software", name=name, url=url) for name, url in zip(names, [*pages, None])]

    assert [it.name for it in phase_utils.tied(items, "", OVERVIEW)] == names[1:]
    assert [it.name for it in phase_utils.tied(items, "Our code dare_sem", OVERVIEW)] == names


def test_code_on_a_branch_links_the_repository_the_documents_give(monkeypatch):
    git, lab = "https://github.com/org/big", "https://gitlab.example/org/crowd"
    items = [
        Item(kind="software", name="bigXcrowd", url=git, year="2026", documented=True),
        Item(kind="software", name="crowdXbig", url=lab, year="2026", documented=True),
    ]
    serve(monkeypatch, {git: "A big program"})
    monkeypatch.setattr(service.web, "opened", lambda url: "page" if url == f"{git}/tree/bigXcrowd" else None)
    fields = {"own_page": False, "by_others": False, "reason": ""}
    judge(monkeypatch, [Verdict(number=1, about="Simulationscode", **fields), Verdict(number=2, **fields)])

    [software] = service.verified(items, "Code on the branch bigXcrowd and the branch crowdXbig", OVERVIEW)

    assert [(it.name, it.url, it.about) for it in software.items] == [
        ("bigXcrowd", f"{git}/tree/bigXcrowd", "Simulationscode"),
        ("crowdXbig", lab, "Programmcode"),
    ]


def test_results_the_check_leaves_out_are_checked_again_from_the_passage_that_names_them(monkeypatch):
    first, second = "https://arxiv.org/abs/1", "https://arxiv.org/abs/2"
    papers = [
        Item(kind="publications", name="Open Vector Cores", url=first, year="2026"),
        Item(kind="publications", name="Fusion Plasma Multigrid", url=second, year="2026"),
    ]
    menu = "Menu and cookies " * 200
    serve(
        monkeypatch, {first: f"{menu} Open Vector Cores. We build", second: f"{menu} Fusion Plasma Multigrid. We solve"}
    )
    off_topic = Verdict(number=2, own_page=True, by_others=False, ours=False, reason="another subject")
    replies, tasks = iter([[own(1)], [off_topic]]), []

    def complete(messages, schema, **_):
        tasks.append(messages[0]["content"])
        return Verdicts(verdicts=next(replies))

    monkeypatch.setattr(service.llm, "complete", complete)

    [publications] = service.verified(papers, "", OVERVIEW, about="DARE: open vector cores")

    assert [(it.name, it.url) for it in publications.items] == [("Open Vector Cores", first)]
    assert "Open Vector Cores. We build" in tasks[0]
    assert "2. publications: Fusion Plasma" in tasks[1]
    assert "1. publications: Open" not in tasks[1]
    assert all("# The project\nDARE: open vector cores" in task for task in tasks)


def test_the_results_explain_their_own_names_in_the_glossary(monkeypatch):
    def complete(*_, **__):
        raise AssertionError("no model call for a term a result explains")

    monkeypatch.setattr(service.llm, "complete", complete)
    vex = Item(kind="prototypes", name="VEX", about="Vektorrecheneinheit für Supercomputer")
    introduction = Introduction(
        summary="S", logic=LOGIC, status="VEX läuft.", outputs=[Output(kind="prototypes", items=[vex])]
    )

    [term] = service.tidy(introduction, "VEX").glossary

    assert (term.term, term.explanation) == ("VEX", "Vektorrecheneinheit für Supercomputer")


def test_a_result_counts_when_all_words_of_its_name_appear_in_the_sources():
    items = [
        Item(kind="prototypes", name="BikeActions bicycle", year="2026"),
        Item(kind="prototypes", name="Phantom bicycle", year="2026"),
    ]

    [prototypes] = service.verified(items, "BikeActions: a bicycle of cyclists", ENDED)

    assert [item.name for item in prototypes.items] == ["BikeActions"]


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
    assert utils.address("https://ar5iv.labs.arxiv.org/html/1803.10892") == "https://arxiv.org/abs/1803.10892"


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


def test_publications_stay_with_or_without_a_page_unless_the_check_finds_them_another_projects(monkeypatch):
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
    judge(monkeypatch, [own(1), own(2), Verdict(number=3, own_page=True, by_others=False, ours=False, reason="")])
    material = " ".join(item.name for item in papers)

    [publications] = service.verified(papers, material, ENDED)

    assert [(item.name, item.url) for item in publications.items] == [
        (papers[2].name, drive),
        (papers[4].name, None),
        (papers[1].name, None),
        (papers[0].name, walk),
    ]


def test_only_the_lists_that_name_the_project_are_read(monkeypatch):
    lists = [f"https://lab{n}.example/publications" for n in range(5)]
    seen = {url: {"title": url, "content": "Papers of the lab"} for url in lists}
    seen[lists[4]]["content"] = "Publications of the DARE project"
    read = serve(monkeypatch, {url: "a list" for url in lists})
    monkeypatch.setattr(service.llm, "complete", lambda messages, schema, **_: Listing())

    service.listed_publications(seen, "DARE")

    assert read == [lists[4]]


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


def test_datasets_and_software_need_a_name_not_a_description_and_stay_without_a_page(monkeypatch):
    repo, paper = "https://github.com/lab/rissnet", "https://data.example/multimodal"
    described = (
        "Multimodal dataset for the detection and quantification of cracks in concrete using image and spatial data"
    )
    items = [
        Item(kind="datasets", name=described, url=paper, year="2026"),
        Item(kind="datasets", name="CrackSet", year="2025"),
        Item(kind="software", name="RissNet", url=repo, year="2025"),
        Item(kind="prototypes", name="Sensor bicycle for recordings", year="2025"),
        Item(kind="prototypes", name="AVA research vehicle", year="2025"),
    ]
    serve(monkeypatch, {repo: "RissNet code", paper: described})
    judge(monkeypatch, [own(1), own(2)])

    outputs = service.verified(items, f"{described} CrackSet RissNet Sensor bicycle for recordings AVA", ENDED)

    assert [(output.kind, [(it.name, it.url) for it in output.items]) for output in outputs] == [
        ("datasets", [("CrackSet", None)]),
        ("software", [("RissNet", repo)]),
        ("prototypes", [("Sensor bicycle for recordings", None), ("AVA", None)]),
    ]


def test_planned_results_stand_with_the_others_of_their_kind_and_go_once_the_project_has_ended():
    items = [
        Item(kind="prototypes", name="Chip", planned=True),
        Item(kind="prototypes", name="Old Set", year="2020"),
        Item(kind="prototypes", name="New Set", year="2024"),
        Item(kind="prototypes", name="Board", planned=True),
    ]

    ended = service.verified(items, "Chip Old Set New Set Board", ENDED)
    running = service.verified(items, "Chip Old Set New Set Board", OVERVIEW.model_copy(update={"period": None}))

    assert [(output.kind, len(output.items)) for output in ended] == [("prototypes", 1)]
    assert running == [Output(kind="prototypes", items=items)]


def test_a_name_counts_as_the_documents_only_when_they_write_it_as_a_whole():
    documents = "Ontologie + Wissensgraph (Neo4j). AR steht hier für etwas anderes. KI-basierte Schadenserkennung."
    items = [
        Item(kind="prototypes", name="Ontologie + Wissensgraph"),
        Item(kind="prototypes", name="AR-Schadenserkennung"),
    ]

    assert [it.name for it in phase_utils.written(items, documents)] == ["Ontologie + Wissensgraph"]


def test_a_paper_listed_under_two_titles_counts_once_with_its_link(monkeypatch):
    doi = "https://doi.org/10.5194/calibration"
    papers = [
        Item(kind="publications", name="Hybrid Calibration between a Laser Scanner and Camera Using Geodetic Targets"),
        Item(
            kind="publications",
            name="Hybrid Calibration between a Laser Scanner and Camera Using hourglass targets",
            url=doi,
        ),
    ]

    assert [(it.name, it.url) for it in phase_utils.unique(papers)] == [(papers[1].name, doi)]


def test_none_written_as_an_address_is_no_address_and_a_list_suffix_no_part_of_a_title():
    assert utils.address("none") is None
    assert utils.address(" null ") is None
    [publications] = phase_utils.grouped([Item(kind="publications", name="Semantic Segmentation | Request PDF")])
    assert publications.items[0].name == "Semantic Segmentation"


def test_a_description_used_as_a_name_stays_whole_while_a_proper_name_loses_its_kind():
    items = [
        Item(kind="prototypes", name="prototype dashboard application"),
        Item(kind="prototypes", name="HABIT benchmark code"),
    ]

    [prototypes] = phase_utils.grouped(items)

    assert [it.name for it in prototypes.items] == ["prototype dashboard application", "HABIT"]


def test_a_paper_named_in_quotes_or_by_the_start_of_its_title_counts_once():
    names = ['"SatMap"', "PlanFormer: Unified Prediction and Planning", '"PlanFormer"', "SatMap: Maps as Prior"]
    items = [Item(kind="publications", name=name, year="2026") for name in names]

    [publications] = service.verified(items, " ".join(names), OVERVIEW)

    assert [it.name for it in publications.items] == [names[3], names[1]]


def test_a_made_up_title_the_project_itself_and_a_default_branch_are_no_results(monkeypatch):
    page = "https://ieee.example/1"
    items = [
        Item(kind="publications", name="HABIT: Human Action Benchmark", year="2026"),
        Item(kind="publications", name="HABIT Benchmark for Action", url=page, year="2026"),
        Item(kind="publications", name="DARE: Vector Cores for Everyone", year="2026"),
        Item(kind="software", name="main", year="2026", documented=True),
    ]
    material = "HABIT: Human Action Benchmark. DARE: Vector Cores for Everyone. The main branch"
    serve(monkeypatch, {page: "HABIT: Human Action Benchmark for IEEE"})

    [publications] = service.verified(items, material, OVERVIEW)

    assert [it.name for it in publications.items] == ["HABIT: Human Action Benchmark"]


def test_a_name_loses_its_kind_and_a_list_suffix_but_a_description_stays_whole():
    names = ["prototype dashboard application", "HABIT benchmark code", "VR-based simulation environment"]
    paper = Item(kind="publications", name="Semantic Segmentation | Request PDF")

    [papers, prototypes] = phase_utils.grouped([paper, *(Item(kind="prototypes", name=name) for name in names)])

    assert [it.name for it in papers.items] == ["Semantic Segmentation"]
    assert [it.name for it in prototypes.items] == [names[0], "HABIT", names[2]]


def test_a_placeholder_is_no_result_even_where_the_documents_hold_the_word():
    names = ["none", "Keine", "keine Angabe", "Nonewater Patent"]
    items = [Item(kind="patents", name=name) for name in names]

    kept = phase_utils.evidenced(items, "Patents: none. Keine Angabe. Nonewater Patent", None)

    assert [it.name for it in kept] == ["Nonewater Patent"]


def test_the_project_itself_and_a_prototype_named_twice_are_no_extra_results():
    names = [
        "DARE – Plattform für Prozessoren",
        "Knowledge Graph for Ontology-aligned Inspection Data",
        "Knowledge Graph – Inspektionsdaten",
        "Kamera-Halterung",
    ]
    items = [Item(kind="prototypes", name=name, documented=True) for name in names]
    material = " ".join(item.name for item in items)

    [prototypes] = service.verified(items, material, OVERVIEW)

    assert [it.name for it in prototypes.items] == [
        "Knowledge Graph for Ontology-aligned Inspection Data",
        "Kamera-Halterung",
    ]


def test_a_prototype_whose_name_holds_another_ones_is_the_same_prototype():
    items = [
        Item(kind="prototypes", name="dashboard application", about="Interaktive Visualisierung"),
        Item(kind="prototypes", name="prototype dashboard application"),
        Item(kind="prototypes", name="custom mount"),
    ]

    assert [it.name for it in phase_utils.unique(items)] == ["dashboard application", "custom mount"]


def test_a_result_the_documents_name_only_loses_a_link_to_someone_elses_page(monkeypatch):
    post = "https://www.linkedin.example/posts/other-graph"
    graph = Item(kind="prototypes", name="Knowledge Graph", url=post, year="2025", documented=True)
    serve(monkeypatch, {post: "Knowledge Graph: my own open-source package"})
    judge(monkeypatch, [Verdict(number=1, own_page=False, by_others=True, reason="a third party's package")])

    [prototypes] = service.verified([graph], "Knowledge Graph", OVERVIEW)

    assert [(it.name, it.url) for it in prototypes.items] == [("Knowledge Graph", None)]


def test_a_researchgate_page_counts_as_a_papers_own_page():
    assert "ResearchGate" in " ".join(service.prompts.CHECK_TASK.split())


def test_a_persons_home_page_is_no_results_page():
    car = Item(kind="prototypes", name="AVA", year="2026")

    assert not phase_utils.fits(car, "https://someone.github.io")
    assert not phase_utils.fits(car, "https://someone.github.io/")
    assert phase_utils.fits(car, "https://someone.github.io/car")
    assert phase_utils.fits(car, "https://ava.github.io/")


def test_a_result_of_the_documents_only_loses_a_link_to_others_and_an_award_may_be_granted_by_them(monkeypatch):
    post = "https://www.linkedin.example/posts/other-graph"
    items = [
        Item(kind="prototypes", name="Knowledge Graph", url=post, year="2025", documented=True),
        Item(kind="awards", name="Muster-Ideen-Award", year="2026"),
    ]
    serve(monkeypatch, {post: "Knowledge Graph: my own open-source package"})
    judge(monkeypatch, [Verdict(number=n, own_page=False, by_others=True, reason="someone else's") for n in (1, 2)])

    outputs = service.verified(items, "The Knowledge Graph won the Muster-Ideen-Award", OVERVIEW)

    assert [(it.name, it.url) for output in outputs for it in output.items] == [
        ("Knowledge Graph", None),
        ("Muster-Ideen-Award", None),
    ]


def test_one_name_counts_once_unless_each_kind_has_a_page_of_its_own():
    data, code = "https://zenodo.example/1", "https://github.com/lab/crackset"
    items = [
        Item(kind="datasets", name="Walk-the-Talk"),
        Item(kind="software", name="Walk-the-Talk"),
        Item(kind="datasets", name="CrackSet", url=data),
        Item(kind="software", name="CrackSet", url=code),
        Item(kind="publications", name="CrackSet"),
    ]

    assert [(it.kind, it.name) for it in phase_utils.once(items)] == [
        ("datasets", "Walk-the-Talk"),
        ("datasets", "CrackSet"),
        ("software", "CrackSet"),
        ("publications", "CrackSet"),
    ]


def test_a_foreign_tool_a_second_name_and_a_bare_abbreviation_are_no_results_and_short_names_are_explained(monkeypatch):
    names = ["FastAPI", "Dashboard-Anwendung", "prototype user interface", "AVA", "LIE", "digitale Zwillinge"]
    items = [Item(kind="prototypes", name=name, year="2025", documented=True) for name in names]
    material = (
        f"We built a Dashboard-Anwendung with FastAPI, a {names[2]}. The Slava set. The research vehicle AVA. LIE. "
        "Wir entwickeln digitale Zwillinge"
    )
    fields = {"own_page": False, "by_others": False, "reason": ""}
    tasks = judge(
        monkeypatch,
        [
            Verdict(number=1, tool=True, **fields),
            Verdict(number=2, **fields),
            Verdict(number=3, same_as=2, about="Bedienoberfläche", **fields),
            Verdict(number=4, about="Forschungsfahrzeug", **fields),
            Verdict(number=5, **fields),
            Verdict(number=6, general=True, about="Simulationsmodell", **fields),
        ],
    )

    [prototypes] = service.verified(items, material, ENDED)

    assert [(it.name, it.about) for it in prototypes.items] == [
        ("Dashboard-Anwendung", "Bedienoberfläche"),
        ("AVA", "Forschungsfahrzeug"),
    ]
    assert "4. prototypes: AVA — no page" in tasks[0]
    assert {"tool", "general", "same_as", "about"} <= set(Verdict.model_json_schema()["required"])


def test_a_result_is_linked_where_the_projects_own_page_links_it(monkeypatch):
    site, page = "https://lab.example/funded/stadt/", "https://lab.example/projects/lie/"
    html = '<h3>Results</h3><ul><li><a href="/projects/lie/"><b>LIE</b></a></li><li><a href="">HM video</a></li></ul>'
    monkeypatch.setattr(service.web, "opened", lambda url: html if url == site else None)
    serve(monkeypatch, {page: "LIE: implicit environment features"})
    judge(monkeypatch, [own(1).model_copy(update={"about": "Kartenmodell"})])
    searched = []
    monkeypatch.setattr(service.web, "gather", lambda queries, results: searched.append(queries) or {})

    links = phase_utils.own_links([site, "https://dead.example"])
    items = [Item(kind="prototypes", name="LIE", year="2025", documented=True)]
    [prototypes] = service.verified(items, "Results LIE", ENDED, links=links)

    assert links == {"lie": page}
    assert [(it.name, it.url, it.about) for it in prototypes.items] == [("LIE", page, "Kartenmodell")]
    assert searched == []


def test_the_passage_on_a_short_name_is_the_one_that_writes_it():
    text = "Julie and Slava. The points lie on a line. " + "x " * 20 + "The planner LIE predicts."

    assert phase_utils.passage(text, "LIE", 20).startswith("e planner LIE")
    assert phase_utils.passage(text, "AVA") == ""


def test_a_title_that_starts_in_its_middle_gets_its_beginning_from_the_documents():
    text = "[7] Bicker J, Kerkmann D. Memilio – a modular epidemics\nsimulation software for multi-scale models. arxiv 2026."

    whole = phase_utils.completed("software for multi-scale models", text)

    assert whole == "Memilio – a modular epidemics simulation software for multi-scale models"
    assert phase_utils.completed("software for something else", text) == "software for something else"


def test_the_state_is_written_again_with_the_checked_results_and_stays_a_draft_if_that_fails(monkeypatch):
    items = [Item(kind="software", name="VEX", about="Offener Kern"), Item(kind="patents", name="Takt", planned=True)]
    introduction = Introduction(
        summary="S", logic=LOGIC, status="Noch keine Ergebnisse.", outputs=[Output(kind="software", items=items)]
    )
    project = {"title": "DARE", "subtitle": "s", "period": "unknown", "profile": "facts", "documents": "d"}
    asked = []

    def complete(messages, schema):
        asked.append(messages[0]["content"])
        if len(asked) > 1:
            raise TimeoutError("no complete reply within 300 s")
        return State(sentences="Ein offener Kern ist veröffentlicht.")

    monkeypatch.setattr(service.llm, "complete", complete)

    assert service.current(introduction, project, "t") == "Ein offener Kern ist veröffentlicht."
    assert "Noch keine Ergebnisse." in asked[0]
    assert "- software: VEX (Offener Kern)\n- software: Takt, planned\n" in asked[0]
    assert service.current(introduction, project, "t") == "Noch keine Ergebnisse."
