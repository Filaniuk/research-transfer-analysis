import ssl
from urllib.error import URLError

import pytest

from report_generator.context.schemas import Context
from report_generator.report.schemas import Report
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections.phase_00_profile.schemas import Fact, Profile, Source
from report_generator.sections.phase_01_overview import service
from report_generator.sections.phase_01_overview.schemas import (
    Contact,
    Institution,
    Kpi,
    Overview,
    Participants,
    Partners,
    Person,
    Rejected,
    Team,
)
from report_generator.sections.phase_01_overview.utils import (
    abbreviated,
    card_email,
    checked,
    full_name,
    hosting,
    institution_by_email,
    job,
    known_institutions,
    known_people,
    mentions,
    on_site,
    passages,
    related,
    separated,
    shown,
    staff_page,
    uncited,
    verified_email,
    works_there,
)

TEXT = (
    "Projekt ISOLDE an 40 Pilotstandorten. Prof. Ada (ada@hm.edu) und Prof. Bob leiten es, Dr. Dan forscht mit. "
    "Infineon koordiniert, die Stiftung Beispiel fördert. Bei Infineon arbeitet der Bereich Power Systems."
)
DOCUMENTS = [Document(name="antrag.pdf", pages=[Page(number=1, text=TEXT)])]
CORDIS = "https://cordis.europa.eu/project/isolde"
STAFF = "https://hm.edu/ada"
LINKEDIN = "https://www.linkedin.com/in/ada"
INFINEON = "https://www.infineon.com/"
IMPRINT = "https://www.infineon.com/imprint"
INVENTED = Fact(topic="team", value="Gerd Grau, Forscher", source="antrag.pdf", quote="Projekt ISOLDE")
PROFILE = Profile(website="https://isolde-project.eu", facts=[INVENTED])
BOB = "https://hm.edu/kontakte_de/contact_detail_1241.de.html"
GROUP = "https://hm.edu/ada/team"
OTHER = "https://hm.edu/werkstoffe/team"
PARTNER = "https://silicon.example/news"
FAY = "https://www.isolde-project.eu/kontakte/phonebook_detail_fay"
PAGE = "Laufzeit: 01.05.2023 - 30.04.2026. Dr. Eve forscht mit. Die Stiftung Beispiel fördert das Projekt. "
PAGE += "Forschungsprojekte der Hochschule Musterstadt."


@pytest.fixture(autouse=True)
def condense(monkeypatch):
    """Offline stand-in for the model's rewrite: the first words that fit."""
    monkeypatch.setattr(
        service.llm, "condense", lambda texts: [" ".join(text.split()[:words]) for text, words in texts]
    )


def institution(name, role="partner", units=()):
    return Institution(name=name, role=role, units=list(units))


def hit(url, content):
    return {"url": url, "title": "", "content": content}


def test_overview_reads_the_documents_once_and_finds_each_contact_with_two_searches(monkeypatch):
    post = "https://www.linkedin.com/posts/bob-activity-1"
    searched = {
        STAFF: hit(STAFF, "Dan: dan@hm.edu"),
        LINKEDIN: hit(LINKEDIN, "Ada – Professorin, HM"),
        IMPRINT: hit(IMPRINT, f"Kontakt: info@infineon.com, {INFINEON}"),
        post: hit(post, "Bob posted"),
        BOB: hit(BOB, "Prof. Bob, Hochschule München"),
    }
    contacts = {
        "Dan": Contact(email="dan@hm.edu", source=STAFF),
        "Infineon": Contact(email="info@infineon.com", source=IMPRINT, page=INFINEON),
    }
    calls, looked_up = [], []

    def complete(messages, schema, model=None, thinking=True):
        [prompt] = messages
        calls.append(schema)
        assert "Rival GmbH" not in prompt["content"]
        if schema is Overview:
            assert "Projekt ISOLDE an 40 Pilotstandorten" in prompt["content"]
            assert PAGE in prompt["content"]
            return Overview(
                title="Isolde",
                host="Hochschule Musterstadt",
                subtitle="Das Projekt entwickelt sichere RISC-V-Systeme für die Industrie, um Europas Autonomie zu stärken.",
                period="06/2023 – 05/2026",
                kpis=[
                    Kpi(label="Förderung", value="38.7 Millionen Euro", source=CORDIS),
                    Kpi(label="Patente", value="12", source="https://invented.example/isolde"),
                    Kpi(label="Start", value="01.05.2023", source="antrag.pdf, S. 1"),
                    Kpi(label="Budget", value="38,7 Mio. €", source=CORDIS),
                    Kpi(label="Pilotstandorte", value="40", source="antrag.pdf, S. 1"),
                ],
                leads=[
                    Person(name="Prof. Ada", institution="Hochschule München", email="ada@hm.edu"),
                    Person(name="Prof. Bob"),
                ],
                researchers=[
                    Person(name="Dr. Dan"),
                    Person(name="Ada"),
                    Person(name="Erfundene Person"),
                    # only in the fact sheet
                    Person(name="Gerd Grau"),
                ],
                institutions=[
                    institution("Infineon", "coordinator", ["Power Systems"]),
                    institution("Fraunhofer IESE"),
                ],
            )
        if schema is Team:
            assert "Projekt ISOLDE an 40 Pilotstandorten" in prompt["content"]
            assert not thinking
            long = "Wissenschaftlicher Mitarbeiter am Institut für Material- und Bauforschung der Hochschule"
            return Team(people=[Person(name="Dr. Dan", position=long), Person(name="Keine weiteren Mitarbeitenden")])
        if schema is Rejected:
            assert all(it in prompt["content"] for it in ("Dr. Dan", "Dr. Eve", "Fay Fink"))
            return Rejected()
        raise AssertionError(f"no model call for {schema.__name__}")

    def research(task, schema, max_searches, results=5, rounds=3):
        if schema is Contact:
            assert max_searches == 2
            name = next(
                name
                for name in ("Ada", "Bob", "Dan", "Eve", "Infineon", "Silicon", "Stiftung", "Musterstadt")
                if name in task
            )
            looked_up.append(name)
            return contacts.get(name, Contact()), searched
        if schema is Team:
            assert max_searches == 4 + 2 * 4
            listed = ("Infineon", "Power Systems", "Silicon Partner", "Stiftung Beispiel", "Prof. Ada", "Prof. Bob")
            assert all(it in task for it in listed)
            people = [Person(name="Fay Fink", institution="Infineon"), Person(name="Gil Grün", institution="Infineon")]
            seen = {
                GROUP: hit(GROUP, "Projekt ISOLDE, Team von Prof. Ada: Fay Fink"),
                OTHER: hit(OTHER, "Gil Grün, Institut für Werkstoffe"),
            }
            return Team(people=people), seen
        if schema is Partners:
            assert "Infineon" in task
            silicon = Institution(name="Silicon Partner")
            return Partners(institutions=[silicon]), {PARTNER: hit(PARTNER, "Silicon Partner im Projekt ISOLDE")}
        assert schema is Participants
        assert (max_searches, results) == (service.DISCOVERY_SEARCHES, service.RESULTS_PER_SEARCH)
        assert PAGE in task
        found = Participants(
            researchers=[Person(name="Dr. Eve")],
            institutions=[
                institution("Infineon", units=["Power Systems", "Erfundene Abteilung"]),
                institution("Stiftung Beispiel", "funder"),
                institution("Stiftung Beispiel", "partner"),
            ],
        )
        seen = {CORDIS: hit(CORDIS, "EU contribution 38,7 Mio."), "https://isolde-project.eu": hit("x", "Dr. Eve")}
        return found, seen

    def fetched(url):
        pages = {BOB: b"<h1>Prof. Bob</h1>", INFINEON: b"Infineon Technologies", FAY: b"<h1>Fay Fink</h1> Kontakt"}
        if url not in pages:
            raise OSError("404")
        return pages[url]

    def on_site(query, results, domains):
        assert domains == ("isolde-project.eu",)
        news = hit("https://isolde-project.eu/news/ada", "Ada spricht über ISOLDE")
        return {"Fay Fink": [hit(FAY, "Fay Fink, Team")], "Ada": [news]}.get(query, [])

    monkeypatch.setattr(service.web, "searched", on_site)
    monkeypatch.setattr(service.web, "fetched", fetched)
    monkeypatch.setattr(service.llm, "complete", complete)
    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(service.web, "extract", lambda url: "EU contribution € 38 700 000" if url == CORDIS else PAGE)

    canvas = Document(name="canvas.pdf", pages=[Page(number=1, text="Rival GmbH verkauft Chips.")])
    context = Context(id="c1", title="ISOLDE", files=[], documents=[*DOCUMENTS, canvas])
    background = Source(name="canvas.pdf", kind="other", about="Wettbewerber", own=False)
    overview = service.build(context, Report(profile=PROFILE.model_copy(update={"documents": [background]})))

    assert sorted(it.__name__ for it in calls) == ["Overview", "Rejected", "Team"]
    assert {"Ada", "Dan", "Infineon"} <= set(looked_up)
    assert "Fay" not in looked_up
    assert [(kpi.label, kpi.value) for kpi in overview.kpis] == [("Förderung", "38.7 Mio. €"), ("Pilotstandorte", "40")]
    assert (overview.title, overview.period) == ("ISOLDE", "05/2023 – 04/2026")
    assert overview.subtitle == "Das Projekt entwickelt sichere RISC-V-Systeme für die"
    assert overview.website == "https://isolde-project.eu"
    ada, bob = overview.leads
    assert (ada.institution, ada.email, ada.page) == ("Hochschule München", "ada@hm.edu", None)
    assert (bob.institution, bob.email, bob.page) == (None, None, None)
    fay, dan, eve = overview.researchers
    assert (dan.name, dan.email, dan.page, eve.name, eve.email, fay.name, fay.page) == (
        "Dr. Dan",
        "dan@hm.edu",
        None,
        "Dr. Eve",
        None,
        "Fay Fink",
        FAY,
    )
    infineon, host, partner, foundation = overview.institutions
    assert (host.name, partner.name) == ("Hochschule Musterstadt", "Silicon Partner")
    assert (infineon.role, infineon.units, foundation.name, foundation.role) == (
        "coordinator",
        ["Power Systems"],
        "Stiftung Beispiel",
        "funder",
    )
    assert (infineon.email, infineon.page) == ("info@infineon.com", INFINEON)
    assert foundation.email is None


def without_pages(monkeypatch, answers=None):
    """Fakes the contact research by name, without page loads."""
    tasks = []

    def research(task, schema, max_searches, results=5, rounds=3):
        assert (schema, max_searches) == (Contact, 2)
        tasks.append(task)
        return next((it for name, it in (answers or {}).items() if f'"{name}"' in task), (Contact(), {}))

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(service.web, "searched", lambda *args, **kwargs: [])
    monkeypatch.setattr(service.web, "fetched", lambda url: (_ for _ in ()).throw(OSError("404")))
    return tasks


def test_without_search_results_a_person_keeps_the_email_of_the_documents(monkeypatch):
    overview = Overview(
        title="ISOLDE", subtitle="s", leads=[Person(name="Prof. Dr.-Ing. Ada Muster", email="ada@hm.edu")]
    )
    tasks = without_pages(monkeypatch)

    service.contact(overview, "Kontakt: ada@hm.edu")

    [task] = tasks
    assert '"Ada Muster"' in task
    assert overview.leads[0].email == "ada@hm.edu"


def test_an_email_found_on_the_web_counts_only_on_a_domain_of_the_project(monkeypatch):
    team = [Person(name="S. Wenzel", institution="Hochschule München"), Person(name="T. Müller")]
    overview = Overview(
        title="AInspect2Twin",
        subtitle="s",
        website="https://www.hm.edu/projekt",
        researchers=team,
        institutions=[Institution(name="Hochschule München")],
    )
    lmu, hm = "https://x.example/wenzel", "https://x.example/mueller"
    seen = {lmu: hit(lmu, "Kontakt: wenzel@math.lmu.de"), hm: hit(hm, "Kontakt: t.mueller@hm.edu")}
    without_pages(
        monkeypatch,
        {
            "S. Wenzel": (Contact(email="wenzel@math.lmu.de", source=lmu), seen),
            "T. Müller": (Contact(email="t.mueller@hm.edu", source=hm), seen),
        },
    )

    service.contact(overview, "")

    assert [it.email for it in overview.researchers] == [None, "t.mueller@hm.edu"]


def test_a_contact_counts_only_where_it_stands_on_the_page_the_model_names(monkeypatch):
    ada, team, hm = "https://hm.example/ada", "https://hm.example/team", "https://hm.example/"
    polimi, foundation = "https://www.polimi.example/", "https://fondazione.example/"
    pages = {
        ada: b"<h1>Ada Muster</h1><a href='mailto:ada.muster@hm.example'>E-Mail</a>",
        team: b"<h1>Team</h1>",
        hm: b"<title>Die Hochschule f\xc3\xbcr angewandte Wissenschaften</title><p>Poststelle: post@hm.example</p>",
        polimi: b"<title>Home | PoliMi</title><p>Contatti</p>",
        foundation: b"<title>Fondazione Politecnico</title><p>info@fondazione.example</p>",
    }
    overview = Overview(
        title="DARE",
        subtitle="s",
        leads=[Person(name="Ada Muster", institution="Hochschule München")],
        researchers=[Person(name="Bo Beispiel", institution="Hochschule München")],
        institutions=[
            Institution(name="Hochschule München"),
            Institution(name="Politecnico di Milano"),
        ],
    )
    tasks = without_pages(
        monkeypatch,
        {
            "Ada Muster": (Contact(email="ada.muster@hm.example", source=ada, page=ada), {}),
            "Bo Beispiel": (Contact(email="bo.beispiel@hm.example", source=ada, page=team), {}),
            "Hochschule München": (Contact(email="post@hm.example", source=hm, page=hm), {}),
            "Politecnico di Milano": (Contact(email="info@fondazione.example", source=foundation, page=polimi), {}),
        },
    )
    monkeypatch.setattr(service.web, "fetched", lambda url: pages[url])

    service.contact(overview, "")

    assert len(tasks) == 4
    lead, researcher = overview.leads[0], overview.researchers[0]
    assert (lead.email, lead.page) == ("ada.muster@hm.example", ada)
    assert (researcher.email, researcher.page) == (None, None)
    [hm_row, polimi_row] = overview.institutions
    assert (hm_row.email, hm_row.page) == ("post@hm.example", hm)
    assert (polimi_row.email, polimi_row.page) == (None, polimi)


@pytest.mark.parametrize(
    ("page", "expected"),
    [
        ("Ulf Muster, Professor an der Technischen Universität Neustadt", "Universität Altstadt"),
        ("Ulf Muster, Professor an der Technische Universität Neustadt", "Technische Universität Neustadt"),
        ("Ulf Muster, Universität Altstadt, mit der Technische Universität Neustadt", "Universität Altstadt"),
        ("Eva Beispiel, Technische Universität Neustadt", "Universität Altstadt"),
    ],
)
def test_a_persons_institution_is_corrected_only_by_a_page_that_names_them_there_and_not_at_the_other(
    monkeypatch, page, expected
):
    person = Person(name="Ulf Muster", institution="Universität Altstadt")
    places = [Institution(name=it) for it in ("Universität Altstadt", "Technische Universität Neustadt")]
    url = "https://x.example/ulf"
    tasks = without_pages(
        monkeypatch, {"Ulf Muster": (Contact(institution="Technische Universität Neustadt"), {url: hit(url, page)})}
    )

    service.contact(Overview(title="M", subtitle="s", researchers=[person], institutions=places), "")

    assert person.institution == expected
    assert "Universität Altstadt; Technische Universität Neustadt" in tasks[0]
    assert all("Universität Altstadt;" not in task for task in tasks[1:])


def test_an_institutions_start_page_may_follow_from_its_other_pages_a_persons_page_has_to_be_found(monkeypatch):
    overview = Overview(
        title="M",
        subtitle="s",
        leads=[Person(name="Ada Muster", institution="Universität Altstadt")],
        institutions=[Institution(name="Universität Altstadt")],
    )
    tasks = without_pages(monkeypatch)

    service.contact(overview, "")

    [person] = [task for task in tasks if '"Ada Muster"' in task]
    [place] = [task for task in tasks if 'the institution "' in task]
    assert "if you found only other pages of that website, its start page" in place
    assert "exactly as found" not in place
    assert "page: their own profile" in person
    assert "exactly as found" in person


def test_a_person_without_an_institution_gets_the_listed_one_a_page_names_them_at(monkeypatch):
    person, places = Person(name="Ulf Muster"), [Institution(name="Universität Altstadt")]
    url = "https://x.example/ulf"
    answer = Contact(institution="Universität Altstadt"), {url: hit(url, "Ulf Muster, Universität Altstadt")}
    without_pages(monkeypatch, {"Ulf Muster": answer})

    service.contact(Overview(title="M", subtitle="s", leads=[person], institutions=places), "")

    assert person.institution == "Universität Altstadt"
    assert "institution" in Person.model_json_schema()["required"]


def test_an_institution_not_listed_never_replaces_a_persons(monkeypatch):
    person = Person(name="Ulf Muster", institution="Universität Altstadt")
    url = "https://x.example/ulf"
    answer = Contact(institution="Firma Fremd"), {url: hit(url, "Ulf Muster, Firma Fremd")}
    without_pages(monkeypatch, {"Ulf Muster": answer})
    places = [Institution(name="Universität Altstadt")]

    service.contact(Overview(title="M", subtitle="s", researchers=[person], institutions=places), "")

    assert person.institution == "Universität Altstadt"


def test_a_kpi_is_a_number_from_the_sources_never_a_date_and_amounts_are_written_short():
    kpis = [
        Kpi(label="Förderung", value="2 Millionen Euro"),
        Kpi(label="Budget", value="1,5 Milliarden EUR"),
        Kpi(label="Projektstart", value="01.09.2024"),
        Kpi(label="Ende", value="08/2028"),
        Kpi(label="Erfunden", value="7"),
        Kpi(label="Zuwendung", value="drei Millionen Euro"),
        Kpi(label="Standorte", value="drei"),
        Kpi(label="Zuschuss", value="2 Mio. €"),
        Kpi(label="5 Millionen Euro", value="5 Mio. €"),
        Kpi(label="Fördersumme", value="2,000,000 EUR"),
        Kpi(label="Eigenmittel", value="2.500.000 Euro"),
        Kpi(label="Gesamtbudget", value="ca. € 62,2 million"),
    ]
    material = "2 Millionen Euro, 1,5 Mrd., Start 01.09.2024 bis 08/2028, drei Millionen Euro, 5 Mio. Euro"
    material += ", 2,000,000 EUR, 2.500.000 Euro, ca. € 62,2 million"

    kept = checked(kpis, material)

    assert [(kpi.label, kpi.value) for kpi in kept] == [
        ("Förderung", "2 Mio. €"),
        ("Budget", "1,5 Mrd. €"),
        ("Zuwendung", "3 Mio. €"),
        ("Eigenmittel", "2,5 Mio. €"),
        ("Gesamtbudget", "62,2 Mio. €"),
    ]


def test_funding_is_shown_only_as_the_total_an_official_page_or_the_project_itself_states(monkeypatch):
    ministry, news = "https://www.forschung-bmftr.example/isolde", "https://news.example/isolde"
    pages = {
        ministry: "Gesamte Fördersumme: 618.764 EUR Hochschule B Gesamte Fördersumme: 446.226 EUR Laufzeit 2024",
        CORDIS: "Overall budget € 1 642 649 Net contribution € 618 764 Net contribution € 446 226",
        "https://isolde-project.eu/about": "Das Projekt wird mit 2,5 Millionen Euro gefördert.",
        news: "Das Projekt erhält eine Förderung von 2,5 Mio. Euro.",
    }
    monkeypatch.setattr(service.web, "extract", pages.get)
    own = "gesamtbudget: 3.000.000,00 euro"

    def shown_from(value, source):
        funders = ["Bundesministerium für Forschung (BMFTR)"]
        [kpi] = checked([Kpi(label="Förderung", value=value, source=source)], value)
        return service.funded(kpi, PROFILE, funders, own, {})

    assert not shown_from("618.764 EUR", ministry)
    assert not shown_from("446.226 €", ministry)
    assert shown_from("1.642.649 EUR", CORDIS)
    assert not shown_from("618.764 EUR", CORDIS)
    assert shown_from("2,5 Mio. €", "https://isolde-project.eu/about")
    assert not shown_from("2,5 Mio. €", news)
    assert shown_from("3 Mio. €", "antrag.pdf, S. 2")
    assert not shown_from("4 Mio. €", "antrag.pdf, S. 2")


def test_medical_and_teaching_titles_are_no_part_of_a_name():
    names = [
        "PD Dr. Ada Lovelace",
        "MPH Dr. med. Eva Stein",
        "Univ.-Prof. Dr. rer. nat. Bob Berg",
        "Priv.-Doz. Dan Dorn",
    ]

    kept = known_people([Person(name=name) for name in names], " ".join(names).casefold())

    assert [service.untitled(it.name) for it in kept] == ["Ada Lovelace", "Eva Stein", "Bob Berg", "Dan Dorn"]


def test_faculties_listed_as_institutions_are_units_of_the_first_university_without_a_coordinator():
    institutions = [
        institution("Stiftung Beispiel", "funder", ["None"]),
        institution("Fakultät für Geoinformation"),
        institution("Hochschule München"),
        institution("Institut für Material- und Bauforschung (IMB)"),
    ]
    text = (
        "stiftung beispiel, fakultät für geoinformation, hochschule münchen, institut für material- und bauforschung "
    )
    text += "(imb), none"

    kept = known_institutions(institutions, text)

    assert [(it.name, it.units) for it in kept] == [
        ("Hochschule München", ["Fakultät für Geoinformation", "Institut für Material- und Bauforschung (IMB)"]),
        ("Stiftung Beispiel", []),
    ]


def test_a_word_every_university_has_never_makes_a_site_its_own():
    assert not on_site("Hochschule München", "https://www.hdbw-hochschule.de/")
    assert on_site("Hochschule München", "https://hm.edu/")
    assert on_site("Nemetschek Innovationsstiftung", "https://www.nemetschek-innovationsstiftung.de/")


def test_a_unit_written_with_the_institutions_initials_is_listed_once():
    names = ["Institut für Softwaretechnologie", "DLR-Institut für Softwaretechnologie", "Institut für Software"]
    center = institution("Zentrum für Luftfahrt (DLR)", units=names)

    [kept] = known_institutions([center], " ".join([center.name, *names]).casefold())

    assert kept.units == ["Institut für Softwaretechnologie", "Institut für Software"]


def test_a_faculty_written_after_its_university_is_its_unit_and_never_the_coordinators():
    both = "Hochschule Musterstadt, Fakultät für Informatik"
    institutions = [
        institution("Beispiel Supercomputing Center", "coordinator"),
        institution("Fakultät für Informatik"),
        institution(both),
    ]
    text = "koordination: beispiel supercomputing center. hochschule musterstadt, fakultät für informatik"

    kept = known_institutions(institutions, text, [Person(name="Ada", institution=both)])

    assert [(it.name, it.units) for it in kept] == [
        ("Beispiel Supercomputing Center", []),
        ("Hochschule Musterstadt", ["Fakultät für Informatik"]),
    ]


def test_the_institution_whose_page_the_project_page_is_always_gets_a_row():
    host = institution("Hochschule Musterstadt")
    rich = [institution(f"Firma {number}", units=["A", "B"]) for number in range(9)]

    rows, names = shown([*rich, host], rich[0], host)

    assert host in rows
    assert host.name not in names


def test_the_host_counts_by_the_project_pages_address_or_where_the_page_names_it():
    site = "https://hm.example/projekte/7.html"

    assert hosting("Hochschule Musterstadt", site, "")
    assert hosting("Politecnico Beispiel", site, "Progetti - Politecnico Beispiel")
    assert not hosting("Beispiel Supercomputing Center", site, "Projektleitung: Ada")
    assert not hosting(None, site, "")


def test_several_people_in_one_entry_are_each_a_person_with_no_institution_of_several():
    joined = Person(name="Ada Muster, Bob Beispiel, Eva Test", institution="Uni A / Uni B", email="x@a.example")
    paired = Person(name="Ida Probe, Max Fall", institution="Uni A")

    people = separated([joined, paired, Person(name="Li, P."), Person(name="Hager-Clukas, Andreas")])

    assert [(it.name, it.institution, it.email) for it in people] == [
        ("Ada Muster", None, None),
        ("Bob Beispiel", None, None),
        ("Eva Test", None, None),
        ("Ida Probe", "Uni A", None),
        ("Max Fall", "Uni A", None),
        ("Li, P.", None, None),
        ("Hager-Clukas, Andreas", None, None),
    ]


def test_people_the_passages_show_as_no_researchers_are_dropped_and_a_failed_check_keeps_all(monkeypatch):
    people = [Person(name="Ada Muster"), Person(name="Sam Journalist")]
    material = ["Autoren: Ada Muster.", "Das Buch von Sam Journalist, Autor, erschien 2020."]
    tasks = []

    def complete(messages, schema):
        tasks.append(messages[0]["content"])
        return schema(numbers=[2, 9])

    monkeypatch.setattr(service.llm, "complete", complete)

    assert [it.name for it in service.researching(people, "MUSTER", material)] == ["Ada Muster"]
    assert "2. Sam Journalist" in tasks[0]
    assert "Das Buch von Sam Journalist" in tasks[0]

    def failing(messages, schema):
        raise TimeoutError

    monkeypatch.setattr(service.llm, "complete", failing)
    assert service.researching(people, "MUSTER", material) == people


def test_a_person_is_judged_from_the_passages_of_the_project_first_also_where_only_the_initial_is_given():
    staff = "Alle Mitarbeitenden: Leon Dietrich, Christian Ewert, M. Sc."
    paper = "MUSTER: Publikationen. A. Kabour , C. Ewert , M. Berekovic"
    others = [f"Liste {number} mit Christian Ewert" for number in range(5)]

    found = passages("Dr. Christian Ewert", "MUSTER", [staff, *others, paper, "MUSTER ohne Namen"])

    assert found[:2] == [paper, staff]
    assert len(found) == 3


def test_an_institutions_site_counts_where_only_our_certificate_check_fails(monkeypatch):
    lead = Person(name="Ada Muster", institution="Universität Musterstadt")
    overview = Overview(
        title="MUSTER",
        subtitle="s",
        leads=[lead],
        institutions=[Institution(name="Universität Musterstadt")],
    )
    site, source = "https://www.uni-musterstadt.example/", "https://x.example/ada"
    seen = {source: hit(source, "ada.muster@uni-musterstadt.example")}
    without_pages(
        monkeypatch,
        {
            "Ada Muster": (Contact(email="ada.muster@uni-musterstadt.example", source=source), seen),
            "Universität Musterstadt": (Contact(page=site), {}),
        },
    )

    def fetched(url):
        raise URLError(ssl.SSLCertVerificationError("unable to get local issuer certificate"))

    monkeypatch.setattr(service.web, "fetched", fetched)

    service.contact(overview, "")

    assert overview.institutions[0].page == site
    assert lead.email == "ada.muster@uni-musterstadt.example"


@pytest.mark.parametrize("degree", ["M. Sc.", "M.Sc.", "B.Eng.", "MSc", "Ph.D.", "MPH", "MSc (Epi)"])
def test_a_degree_after_the_name_is_no_second_person_and_no_part_of_the_name(degree):
    [person] = known_people([Person(name=f"Christian Ewert, {degree}")], "christian ewert")

    assert person.name == "Christian Ewert"


def test_a_person_is_tied_to_the_project_also_where_a_page_writes_the_name_without_accents():
    person = Person(name="A. Nešković", institution="Universität Musterstadt")
    results = {"https://x.example": hit("https://x.example", "MUSTER: Andrija Neskovic")}

    assert related(person, "", results, "MUSTER", [Institution(name="Universität Musterstadt")])


def test_eu_funding_of_another_project_makes_no_funding_agency_the_coordinator():
    institutions = [
        Institution(name="VDI/VDE Innovation"),
        Institution(name="Hochschule Musterstadt"),
    ]
    text = "horizon 2020: anderes projekt. projektträger vdi/vde innovation. koordiniert von der hochschule musterstadt"

    kept = known_institutions(institutions, text, own="fördergeber: bmbf")

    assert [(it.name, it.role) for it in kept] == [
        ("Hochschule Musterstadt", "coordinator"),
        ("VDI/VDE Innovation", "partner"),
    ]


def test_a_home_page_written_without_https_gets_it(monkeypatch):
    overview = Overview(title="M", subtitle="s", institutions=[Institution(name="Uni")])
    without_pages(monkeypatch, {"Uni": (Contact(page="www.uni-musterstadt.example"), {})})
    pages = {"https://www.uni-musterstadt.example": b"Uni"}
    monkeypatch.setattr(service.web, "fetched", pages.__getitem__)

    service.contact(overview, "")

    assert overview.institutions[0].page == "https://www.uni-musterstadt.example"


def test_null_written_as_a_page_is_no_page(monkeypatch):
    overview = Overview(title="M", subtitle="s", institutions=[Institution(name="Uni")])
    without_pages(monkeypatch, {"Uni": (Contact(page="null"), {})})

    service.contact(overview, "")

    assert overview.institutions[0].page is None


def test_initials_never_become_a_stretch_of_running_text():
    assert full_name("S. Keshri", "This work was Supported by Keshri. Author: Shriman Keshri") == "Shriman Keshri"
    assert full_name("S. Keshri", "This work was Supported by Keshri.") is None


def test_initials_become_the_full_name_the_documents_write():
    documents = "Lorenz Krefft1, Ludwig Hoegner2\nCornelius Preidel\nVedant Grilish Dalvi\nFröhlich, D², Krefft, L 1"

    assert full_name("L. Krefft", documents) == "Lorenz Krefft"
    assert full_name("V. G. Dalvi", documents) == "Vedant Grilish Dalvi"
    assert full_name("D. Fröhlich", documents) is None
    assert full_name("Ludwig Hoegner", documents) is None


def test_a_persons_email_carries_their_name():
    text = "ludwig.hoegner@hm.edu lorenz.krefft@hm.edu t.mueller@hm.edu"

    assert verified_email(text, "Ludwig.Hoegner@hm.edu", name="Prof. Dr. Ludwig Hoegner") == "Ludwig.Hoegner@hm.edu"
    assert verified_email(text, "lorenz.krefft@hm.edu", name="VG Dalvi") is None
    assert verified_email(text, "t.mueller@hm.edu", name="T. Müller") == "t.mueller@hm.edu"


def test_an_address_on_a_domain_named_like_the_person_is_a_namesake_companys():
    text = "buerkle@buerkle-gmbh.de lutz.buerkle@bosch.com"

    assert verified_email(text, "buerkle@buerkle-gmbh.de", name="Dr. Lutz Bürkle") is None
    assert verified_email(text, "lutz.buerkle@bosch.com", name="Dr. Lutz Bürkle") == "lutz.buerkle@bosch.com"


def test_researchers_are_the_documents_authors_or_staff_of_a_listed_institution_the_web_ties_to_the_project():
    material = "# Document: a.pdf\nMohan Ramesh, Fabian Flohr\nReferences\n[38] Katharina Winter, Mark Azer\n"
    material += "# Document: b.pdf\nMark Azer, Fabian Flohr"
    own = uncited(material).casefold()
    post = {
        "https://x.example/post": hit(
            "https://x.example/post", "Lutz Bürkle, Max Büttner, Eva Lab, Paul Li, Teo Rossi: STADT:up"
        ),
        "https://x.example/lab": hit("https://x.example/lab", "Ina Ohne arbeitet im Intelligent Vehicles Lab"),
    }
    places = [institution("Hochschule München", units=["Intelligent Vehicles Lab"]), institution("Politecnico")]

    def kept(name, works_at=None):
        return related(Person(name=name, institution=works_at), own, post, "STADT:up", places)

    assert kept("Mohan Ramesh")
    assert kept("Mark Azer")
    assert not kept("Katharina Winter")
    assert kept("Max Büttner", "Hochschule München")
    assert kept("Eva Lab", "Intelligent Vehicles Lab")
    assert kept("Teo Rossi", "Politecnico")
    assert not kept("Dr. Lutz Bürkle", "Robert Bosch GmbH")
    assert not kept("Paul Li")
    assert not kept("Ina Ohne", "Hochschule München")


def test_a_name_that_stands_only_in_a_sites_menu_takes_no_part():
    menu = "Team Bartz, Antonia Berger, Tom Jäger, Veronika Karch, André "
    text = f"{menu} MUSTER {menu} Responsible persons Veronika Jäger, Kevin Lausch (TU) {menu}"
    page = {"https://uni.example/muster": hit("https://uni.example/muster", text)}
    home = institution("Universität Musterstadt")

    def kept(name):
        return related(Person(name=name, institution="Universität Musterstadt"), "", page, "MUSTER", [home])

    assert kept("Dr. Veronika Jäger")
    assert kept("Kevin Harry Lausch")
    assert not kept("Tom Berger")


def test_an_author_the_documents_name_without_the_middle_name_takes_part():
    own = "autoren: sascha muster, eva lab"

    assert related(Person(name="Sascha Alexander Muster", institution="Center"), own, {}, "T", [])
    assert not related(Person(name="Sascha Alexander Lab", institution="Center"), own, {}, "T", [])


def test_an_institution_named_in_english_becomes_the_listed_one_with_the_same_abbreviation():
    places = [institution("Deutsches Zentrum für Luft- und Raumfahrt (DLR)"), institution("Hochschule München")]
    text = "institute of software, german aerospace center (dlr), cologne; national center (nc)"

    assert abbreviated("Institute of Software, German Aerospace Center", text, places) == places[0].name
    assert abbreviated("National Center", text, places) is None
    assert abbreviated("German Aerospace Center", "german aerospace center, cologne", places) is None
    assert abbreviated("German Aerospace Center DLR", "", places) == places[0].name
    assert abbreviated("Zentrum Adlr", "", places) is None
    assert abbreviated(None, text, places) is None


def test_a_funder_in_brackets_behind_the_state_is_the_ministry_and_joined_units_are_listed_once():
    ministry, computing = "Bundesministerium für Forschung", "Fakultät für Informatik und Mathematik"
    learning = "Institut für maschinelles Lernen (IAMLIS)"
    institutions = [
        institution("Hochschule München", units=[f"{computing}, {learning}", computing, learning, "(Informatik)"]),
        institution(f"Bund ({ministry})", "funder"),
        institution("Bund"),
        institution(f"{ministry} (BMFTR)", "funder"),
        institution("Zentrum für Raumfahrt (DLR)"),
    ]
    text = " ".join([it.name for it in institutions] + [computing, learning]).casefold()

    kept = known_institutions(institutions, text)

    assert [(it.name, it.units) for it in kept if it.role != "funder"] == [
        ("Hochschule München", [computing, learning]),
        ("Zentrum für Raumfahrt (DLR)", []),
    ]
    assert len([it for it in kept if it.role == "funder"]) == 1


def test_a_long_affiliation_becomes_the_listed_institution_whose_web_domain_the_email_is_on():
    hm = Institution(name="Hochschule München", page="https://hm.edu/")
    long = "Intelligent Vehicles Lab, Munich University of Applied Sciences, Germany"

    assert institution_by_email(Person(name="M", institution=long, email="m.r@ee.hm.edu"), [hm]) == hm.name
    assert institution_by_email(Person(name="M", institution=long, email="m@tum.de"), [hm]) is None
    assert institution_by_email(Person(name="M", institution=hm.name, email="m@hm.edu"), [hm]) is None

    clinic = Institution(name="Charité", page="https://www.charite.de")
    denkel = Person(name="L. Denkel", institution=hm.name, email="l.denkel@charite.de")
    assert institution_by_email(denkel, [hm, clinic]) == clinic.name


def test_a_placeholder_or_a_role_in_the_project_is_no_position():
    empty = ["Not stated", "nicht angegeben", "Prof. Dr.", "", None]
    roles = ["Projektleitung", "Projektleiterin", "Teammitglied", "Vertreter", "Researcher"]
    roles += ["Projektleitung (laut Projektseite)", "https://lab.example/229960"]

    assert [job(it) for it in [*empty, *roles]] == [None] * 12
    assert job("Wissenschaftlicher Mitarbeiter") == "Wissenschaftlicher Mitarbeiter"
    assert job("Professor of Machine Learning") == "Professor of Machine Learning"


def test_a_person_works_at_an_institution_also_named_shorter_than_its_row():
    row = institution("Hochschule München, Fakultät für Informatik und Mathematik")

    assert works_there(Person(name="Ada", institution="Hochschule München"), row)
    assert works_there(Person(name="Ada", institution="Hochschule München, Fakultät für Informatik"), row)
    assert not works_there(Person(name="Ada", institution="Technische Universität München"), row)
    assert not works_there(Person(name="Ada"), row)


def test_a_press_contact_is_no_researcher():
    own = "projekt stadt:up. **kontakt:** ralf kastner unter t 089 1265-1922. autoren: mohan ramesh"
    page = {"https://hm.edu/news": hit("https://hm.edu/news", own)}
    home = institution("Hochschule München")

    def kept(name):
        return related(Person(name=name, institution="Hochschule München"), own, page, "STADT:up", [home])

    assert kept("Mohan Ramesh")
    assert not kept("Ralf Kastner")


def test_project_roles_and_the_institution_itself_are_no_units():
    institutions = [
        institution("Robert Bosch GmbH", units=["Projektkoordination", "Corporate Research"]),
        institution("gestigon GmbH", units=["gestigon GmbH"]),
        institution("TÜV Rheinland", units=["Projektträger"]),
        institution("Bundesministerium für Wirtschaft", "funder", ["Förderprogramm „Neue Fahrzeugtechnologien“"]),
    ]
    text = "robert bosch gmbh projektkoordination corporate research gestigon gmbh tüv rheinland projektträger "
    text += "bundesministerium für wirtschaft förderprogramm „neue fahrzeugtechnologien“"

    kept = known_institutions(institutions, text)

    assert [(it.name, it.units) for it in kept] == [
        ("Robert Bosch GmbH", ["Corporate Research"]),
        ("gestigon GmbH", []),
        ("TÜV Rheinland", []),
        ("Bundesministerium für Wirtschaft", []),
    ]


def test_a_ministrys_site_is_never_that_of_its_topic():
    name = "Bundesministerium für Wirtschaft und Klimaschutz (BMWK/BMWE)"

    assert not on_site(name, "https://www.klimaschutz.de/kontakt")
    assert on_site(name, "https://www.bmwk.de/kontakt")


def test_names_from_a_publication_list_are_turned_round_and_abbreviated_surnames_dropped():
    people = [Person(name="Li, P."), Person(name="R. Ch."), Person(name="Pechinger, Mathias")]
    text = "li, p., r. ch., pechinger, m."

    assert [person.name for person in known_people(people, text)] == ["P. Li", "M. Pechinger"]


def test_the_leads_institution_gets_the_units_the_stated_coordinator_and_funders_their_role():
    institutions = [
        institution("Robert Bosch GmbH"),
        institution("Hochschule München"),
        institution("Institut für maschinelles Lernen"),
        institution("Bundesministerium für Wirtschaft und Klimaschutz (BMWK)"),
    ]
    text = "projektkoordination: robert bosch gmbh. hochschule münchen, institut für maschinelles lernen. "
    text += "bundesministerium für wirtschaft und klimaschutz (bmwk)"

    leads = [Person(name="Ada", institution="Hochschule München"), Person(name="Bob", institution="Robert Bosch GmbH")]

    kept = known_institutions(institutions, text, leads)

    assert [(it.name, it.role, it.units) for it in kept] == [
        ("Robert Bosch GmbH", "coordinator", []),
        ("Hochschule München", "partner", ["Institut für maschinelles Lernen"]),
        ("Bundesministerium für Wirtschaft und Klimaschutz (BMWK)", "funder", []),
    ]


def test_the_coordinator_is_the_one_the_sources_state_never_one_only_the_model_names():
    institutions = [
        institution("Politecnico di Milano", "coordinator"),
        institution("Musterstadt Supercomputing Center - Centro Nacional (MSC-CNS)"),
        institution("Hochschule München"),
    ]
    text = "förderprogramm: horizon europe. projektträger:\n\nmusterstadt supercomputing center - centro nacional "
    text += "(msc-cns) projektpartner: politecnico di milano, hochschule münchen"

    kept = known_institutions(institutions, text)

    assert [(it.name, it.role) for it in kept] == [
        ("Musterstadt Supercomputing Center - Centro Nacional (MSC-CNS)", "coordinator"),
        ("Politecnico di Milano", "partner"),
        ("Hochschule München", "partner"),
    ]


def test_eight_institutions_get_a_row_the_leads_coordinator_and_funders_first_the_rest_by_name_only():
    home, coordinator, funder = institution("HM"), institution("Bosch", "coordinator"), institution("BMWK", "funder")
    partners = [institution(f"Firma {number}") for number in range(7)]

    rows, names = shown([coordinator, *partners, home, funder], home)

    assert rows == [coordinator, home, *partners[:5], funder]
    assert names == ["Firma 5", "Firma 6"]
    assert shown([coordinator, home, funder], home) == ([coordinator, home, funder], [])


def test_a_full_first_name_counts_only_where_a_source_writes_it_next_to_the_surname():
    people = [
        Person(name="David Fröhlich"),
        Person(name="Andre Dürr"),
        Person(name="Lorenz Krefft"),
        Person(name="Ludwig Hoegner"),
    ]
    text = "fröhlich, d², dürr, a², david müller hält einen vortrag. andré dürr, krefft, lorenz, ludwig hoegner2"

    assert [person.name for person in known_people(people, text)] == [
        "D. Fröhlich",
        "Andre Dürr",
        "Lorenz Krefft",
        "Ludwig Hoegner",
    ]


def test_a_staff_page_is_the_persons_own_contact_page_a_team_list_links_to():
    team = "https://imb.hm.edu/institut/team/index.de.html"
    card = '<span class="contact_name">{}</span><a href="mailto:x@hm.edu">E-Mail</a><a href="{}">Profil</a>'
    pages = {
        team: card.format("Thomas Fröhlich", "/kontakte_de/phonebook_detailseite_8.de.html")
        + card.format("Daniel Fröhlich", "/kontakte_de/phonebook_detailseite_7.de.html")
        + '<a href="/kontakte_de/phonebook_detailseite_9.de.html">Leon Unewisse</a>',
        "https://imb.hm.edu/kontakte_de/phonebook_detailseite_7.de.html": "<h1>Daniel Fröhlich</h1>",
        "https://imb.hm.edu/kontakte_de/phonebook_detailseite_8.de.html": "<h1>Thomas Fröhlich</h1>",
        "https://imb.hm.edu/kontakte_de/phonebook_detailseite_9.de.html": "<h1>Leon Unewisse</h1>",
        "https://hm.edu/news/newsdetail_1": "Daniel Fröhlich hält einen Vortrag",
    }

    def found(name, urls):
        return staff_page(name, urls, lambda url: pages.get(url, ""))

    daniel = "https://imb.hm.edu/kontakte_de/phonebook_detailseite_7.de.html"
    assert found("D. Fröhlich", ["https://hm.edu/news/newsdetail_1", team]) == daniel
    assert found("L. Unewisse", [team]) == "https://imb.hm.edu/kontakte_de/phonebook_detailseite_9.de.html"
    assert found("S. Wenzel", [team]) is None
    pages[daniel] += f'<a href="{team}">Team</a>'
    assert found("D. Fröhlich", [daniel, team]) == daniel


def test_a_team_list_without_a_profile_link_gives_the_email_on_the_persons_card():
    team = (
        '<span class="contact_name">Paul M&uuml;ller</span><a href="mailto:mueller.paul@hm.edu">E-Mail</a>'
        '<span class="contact_name">Tobias Müller</span><a href="mailto:t.mueller@hm.edu">E-Mail</a>'
        '<span class="contact_name">Leon Unewisse</span><a href="mailto:office@hm.edu">E-Mail</a>'
    )

    assert card_email("T. Müller", [team]) == "t.mueller@hm.edu"
    assert card_email("P. Müller", [team]) == "mueller.paul@hm.edu"
    assert card_email("L. Unewisse", [team]) is None


def test_a_staff_page_names_the_person_with_their_initial():
    assert mentions("<h1>dr. daniel fröhlich</h1>", "D. Fröhlich")
    assert mentions("fröhlich, daniel – kontakt", "D. Fröhlich")
    assert mentions("vedant grilish dalvi", "VG Dalvi")
    assert not mentions("<h1>prof. thomas fröhlich</h1>", "D. Fröhlich")
    assert mentions("ludwig hoegner", "Prof. Dr. Ludwig Hoegner")
    assert mentions("vedant girish dalvi", "Vedant Grilish Dalvi")


MSC = "Musterstadt Supercomputing Center (MSC-CNS)"


def test_the_project_site_is_the_leads_institution_page_only_on_a_domain_of_its_name_or_initials():
    assert on_site("Hochschule Musterstadt", "https://hm.example/projekte/7.html")
    assert on_site(MSC, "https://www.msc.example/dare")
    assert on_site("Universität Beispielstadt", "https://www.beispielstadt.example/")
    assert not on_site(MSC, "https://hm.example/projekte/7.html")


def test_a_lead_at_another_institution_than_the_project_sites_gets_no_page_from_it(monkeypatch):
    lead = Person(name="Emre Unal", institution=MSC)
    overview = Overview(
        title="MUSTER",
        subtitle="s",
        website="https://hm.example/projekte/7.html",
        leads=[lead],
        institutions=[Institution(name=MSC, role="coordinator")],
    )
    without_pages(monkeypatch)

    service.contact(overview, "")

    assert overview.institutions[0].page is None


def test_a_person_counts_once_whatever_the_title_and_only_when_the_name_is_in_the_sources():
    people = [
        Person(name="Prof. Dr.-Ing. Ludwig Hoegner"),
        Person(name="Ludwig Hoegner"),
        Person(name="Hoegner, L"),
        Person(name="Anna Erfunden"),
        Person(name="Cornelius Preidel"),
        Person(name="Daniel Fröhlich"),
        Person(name="Keine weiteren"),
        Person(name="VG Dalvi"),
        Person(name="Vedant Grilish Dalvi"),
        Person(name="T Müller"),
    ]
    text = "ludwig hoegner, hoegner, l und cornelius preidel, fröhlich, d², keine weiteren, dalvi, vg², müller, t²"

    kept = known_people(people, text + ", vedant grilish dalvi")

    assert [person.name for person in kept] == [
        "Prof. Dr.-Ing. Ludwig Hoegner",
        "Cornelius Preidel",
        "D. Fröhlich",
        "Vedant Grilish Dalvi",
        "T. Müller",
    ]


def test_an_institution_counts_once_with_all_its_found_units_and_the_funders_last():
    institutions = [
        institution("Stiftung Beispiel", "funder"),
        institution("Hochschule München", "coordinator", ["Fakultät Geoinformation", "Fakultät Erfunden"]),
        institution(
            "Hochschule München University of Applied Sciences",
            "partner",
            ["Machine Learning", "Fakultät Geoinformation"],
        ),
        institution("Firma Erfunden"),
        institution("Labor", "sponsor"),
        institution("Machine Learning"),
        institution("Institut für Werkstoffe"),
    ]
    text = "stiftung beispiel, hochschule münchen university of applied sciences, fakultät geoinformation, machine "
    text += "learning, labor, institut für werkstoffe"

    kept = known_institutions(institutions, text)

    assert [(it.name, it.role, it.units) for it in kept] == [
        (
            "Hochschule München",
            "partner",
            ["Fakultät Geoinformation", "Machine Learning", "Institut für Werkstoffe"],
        ),
        ("Labor", "partner", []),
        ("Stiftung Beispiel", "funder", []),
    ]
