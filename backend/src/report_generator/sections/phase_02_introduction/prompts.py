INTRODUCTION_TASK = """Fill section 02 "Projekteinführung" of a German research report about the project "{title}"
({subtitle}, duration {period}). The report is for a general audience, not for experts: short, plain German, no
long paragraphs. {tense} Write about the project in the third person, never 'wir'. No links or source references in
the texts.

- summary: what the project is about in 1 or 2 short sentences, at most 30 words in total.
- logic: the problem, the approach and the goal, each one phrase of at most 12 words; the approach names the core idea
  of how the project works, as the sources and the fact sheet's 'How the project works as a whole' describe it, not a
  general phrase.
- status: the current state and the main results the sources state, in 1 or 2 short sentences, at most 40 words in
  total. If the sources state no results yet, say so.
- steps: the most important steps in the order the project works, so a reader sees how the parts connect; 2 to 6
  depending on the size of the project, fewer is better. title: what happens in at most 4 words; text: one plain
  sentence on what happens and why, at most 20 words, only what the sources say about that step; where something
  was tested or shown, name only the place the sources give (a test site, a simulator, a lab or city traffic) and
  never turn one into another: 'realistic' is 'realitätsnah', never 'real'; what a source only plans is written as
  planned, e.g. 'Geplant ist, Daten aus Kliniken zu nutzen', and a partner is named only for what a source says it
  does, never because a list names it. technologies: at most 4 technologies used in that step: the named tools a reader
  could look up to understand how the step works, i.e. software, simulators, sensors and devices, or a well-known
  method or model, with their real names exactly as written in the sources, e.g. 'CARLA', 'Vicon' or 'LiDAR', each
  in one step only. A technology is something the project works with, not where it works, how it is scored or how a
  model is tuned: never places or sites, organisations, metrics, scores or benchmarks' measures, optimizers, training
  settings or internal module names, computer hardware such as GPUs, the project's own results (its datasets,
  benchmarks, prototypes, simulation environments) or generic terms in any spelling or language, long or short,
  such as 'LLM', 'Large Language Model', 'KI', 'Motion Capture', 'MoCap', 'Video Encoder', 'Sensoren' or 'Software';
  a technology has its own product or method name. Rather leave the list empty than fill it.
- stakeholders: who profits from the results, in three groups: government (state, ministries, cities and public
  authorities), organisations (companies, research institutions, associations) and people (citizens, road users,
  patients, workers). For each: group: who exactly in it profits most, 1 to 5 words, e.g. 'Kommunen und
  Verkehrsbehörden'; benefits: 3 or 4 concrete gains the results bring them, what they get or can do better, each a
  short, precise phrase of at most 10 words that follows from the sources, e.g. 'Offene Datensätze für eigene
  Tests' or 'Weniger Unfälle an Kreuzungen'. Never what the group does for the project or what it funds, such as
  'Fördert sichere Mobilität' or 'Erprobung neuer Funktionen'.
- Plain language in every text except technologies: describe what something does instead of naming it; avoid
  abbreviations and jargon such as model names or technical methods. Where a technical term cannot be avoided, use
  it and add it to the glossary with a plain explanation of at most 12 words; at most 5 terms.
- Keep the sources' own words for what the project does (e.g. 'automatisiert' where they say automated, not
  'autonom') and never claim more than they say: no 'marktreif', 'sicher' or 'im echten Verkehr' unless a source
  states it.
- Only facts from the documents or search results, never your own knowledge. Do not repeat these figures from the
  first page: {kpis}. Search the web only for what the fact sheet and the documents lack.

# Project fact sheet
{profile}

# Documents
{documents}"""

STATUS_TASK = """Write the current state of the research project "{title}" ({subtitle}, duration {period}) for a German
research report for a general audience. {tense} Write in the third person, never 'wir', without links.

- sentences: what the project has reached so far and what it works on now, in 1 or 2 short, plain German sentences, at
  most 40 words in total. The checked results below stand right after it in the report, so it must fit them: name what
  the most important ones are and show, in plain words instead of their titles, and never say that there are no
  results, publications or software if the list holds some. If the list is empty and the sources state no results,
  say so. Only what the draft, the results and the fact sheet state, never your own knowledge.

# Draft, written before the results were checked
{draft}

# Checked results
{results}

# Project fact sheet
{profile}"""

PUBLICATIONS = "publications"
OTHERS = "datasets, software, prototypes, awards and patents"

PAST = "The project has ended: write summary, status and steps in the past tense."
PRESENT = "The project is running: write in the present tense."

KINDS = """- items: every result of the project, one entry each, with its kind:
  - publications: papers, articles, theses and public reports such as deliverables about this project's work, by any
    of its partners; name: the full title exactly as written; url: its own page at the publisher, the DOI, arXiv or a
    repository such as Zenodo.
  - datasets: data the project released to the public; url: its own page or download page at a data repository such
    as Zenodo, figshare, Mendeley Data, Kaggle, GitHub or the institution's repository. A paper that describes a
    dataset (a data paper, e.g. in Scientific Data) is a publication; its dataset is the repository the paper's data
    availability statement links to.
  - software: code the project released to the public; url: its repository, e.g. on GitHub or GitLab. Data or code
    the project only uses internally is a prototype or nothing.
  - prototypes: what the project itself built and runs or shows, released or not, e.g. a vehicle, a measuring device
    or mount, a dashboard application, a knowledge graph, a processing pipeline, a chip, a test system or a
    demonstrator, each once; the named parts of the project's system count, e.g. each of its chips; never the
    project's whole system or platform as one, which is the project itself; never a device, software or product of
    others it bought or only uses, e.g. a commercial laser scanner or drone, and never a method, a model architecture
    or a technique it only applies, nor the subject it studies or simulates, e.g. 'Unfälle an Kreuzungen'.
  - awards: prizes the project's work received; url: the page of the prize that names it.
  - patents: patents filed for the project's work.
  For every kind but publications: name: its own name without words for its kind, e.g. 'HABIT', not 'HABIT dataset';
  a dataset or software without a name of its own is left out, never named by a description such as
  'Multimodal dataset for crack detection'; a prototype without a name gets the words the sources use for it, at most
  5 words, copied as written there in their language, never translated or made up, e.g. 'Ontologie + Wissensgraph';
  about: what it is, a plain German phrase of at most 5 words without its name, e.g. 'Sensorfahrrad für
  Datenaufnahmen'; for one result listed under two kinds, which part it is, e.g. 'Code des Benchmarks für CARLA'.
  For every kind: url: its own page exactly as written in the sources, or none; never the page of a report, press
  release, news item or list about the whole project; year: the year it was published or released, four digits such
  as '2025', or empty; planned: true if 'in press', 'under review', 'submitted' or not achieved yet.
- Only this project's own results: never works, data or tools of others it only uses or cites, never the project
  itself, and never results of another project with a similar name or acronym. A phase, sub-grant or work package of
  this project is this project, e.g. 'MUSTER SGA1' or 'MUSTER Phase 2' of 'MUSTER'.
- When you are unsure whether something is a result of this project, list it: a later check of every entry against
  its source decides."""

OUTPUTS_TASK = (
    """Find what the project "{title}" ({subtitle}, duration {period}) has produced or will deliver, for a
German research report for a general audience: the results of the whole project, from all its partners, not only of
one institution. This search looks for {focus} only; another search finds the other kinds.
Team of the host institution: {team}

"""
    + KINDS
    + """
- Only what it produced during its duration: nothing from before the project started; events, films, press releases
  and reports about the project are no results. If the project has ended, only results that were achieved.
- Count by listing: first list every result the fact sheet and the documents name, each as its own entry. Then
  search: each paper the documents cite as the team's own, by its exact title; the publication lists of the project
  leads (their profile pages, ORCID, Google Scholar, ResearchGate), never of people known only by an initial; data
  and code repositories (Zenodo, figshare, GitHub) for the project's name and its results; the project's own pages
  on its technology, components, tools and demonstrators; award pages. Read the pages in full. The project's publication list
  is read separately, so do not copy it. Up to 12 of each kind, the most recent first; never merge several items into
  one entry.
- Only facts from the documents or search results, never your own knowledge; URLs exactly as they appear there.

# Project fact sheet
{profile}

# Documents
{documents}"""
)

OWNED_TASK = (
    """List every result of the research project "{title}" that its documents below name, for a German
research report. Team: {team}

"""
    + KINDS
    + """
- Publications are each document below that is itself a paper of the project, its title as written on its first page,
  and every work of the team in the documents' reference lists or text; their year as given with them.
- Software: read the statements on data and code availability. The code of this work itself counts, also as a branch
  of a larger program: name: the branch's name as written, never 'main' or 'master'; url: the repository given with
  it. The larger program does not count.
- Names and links only as written in the documents, a link next to its result; never your own knowledge.

# Documents
{documents}"""
)

LISTS_TASK = """A part of a publication list that may hold publications of the project "{title}".

- papers: every publication of this project in it, one entry each, in the order of the list; there may be many, list
  all of them. On a list of the project itself every entry; on a list of an institution only the entries it marks as
  belonging to this project; on a person's page every entry published during the project's duration, as a later check
  of each paper decides whether it belongs to the project. Never the publications of another project or field that
  only shares its name, e.g. a transport study on the list of a namesake project. title: the full title exactly as written; url: the link given with it to the paper
  itself (publisher, DOI, arXiv or PDF), exactly as written, or none; year: the year given with it.

# The project
{project}

# The list
{pages}"""

CHECK_TASK = """Results of the project "{title}", collected from its documents and the web: for each, the passage of the
page it links to or, without a link, of the sources that names it. Give one verdict for every result, none left out,
judged from that text and the project's description below alone:
- own_page: true only if it has a page and the page is about this very result and fits its kind: a publication's
  page at the publisher, DOI, arXiv, ResearchGate or a repository such as Zenodo; a dataset's page; software's
  repository; a prototype's or award's own page. False without a page, and for a report, press release, news item or
  list about the whole project or several results, a post on social media, a code repository for a dataset or a paper,
  and a page about something else.
- by_others: true only if the text shows that others made the result and the project only uses it.
- ours: false only if the text shows it is no result of this project: a result of another project, e.g. one with the
  same acronym in another field, a publication on another subject than the project's work, also one by a member of
  its team, or no result at all, e.g. an event or the project itself; a phase or sub-grant of this project, e.g.
  'SGA1', is this project. True when the text leaves it open.
- tool: true if the project's own text names it only as something it uses: a library, framework, database or program
  of others, e.g. 'FastAPI' or 'Neo4j', or a technique. False for what the project built itself, also with such tools
  or as its own branch of a program of others.
- general: true if the name is no single thing one could show or hand over, but a general term for what the project
  works on, uses or studies, e.g. 'digitale Zwillinge', 'Daten aus Kliniken' or 'Unfälle an Kreuzungen'. False for one
  thing it built, also without a name of its own, e.g. 'custom mount' or 'dashboard application', and for every
  publication.
- same_as: compare each result with every earlier one below, also across languages: the number of the one that is the
  very same thing under another name, e.g. 'prototype user interface' and 'dashboard application' of one system, or
  'Knowledge Graph' and 'Ontologie + Wissensgraph'; 0 if there is none and for every publication.
- about: for every kind but publications: what it is, 1 to 5 plain, correct German words with a noun and without its
  name, straight to the point, so a reader understands a short name such as 'AVA' at once, e.g. 'Forschungsfahrzeug'
  or 'Drohnendaten von Kreuzungen'; for software what the code does, for a dataset what data it holds. From its own
  page or the project's own text, never from a page about something else and never guessed from the name; empty if
  neither says what it is.

# The project
{project}

# The results
{results}"""
