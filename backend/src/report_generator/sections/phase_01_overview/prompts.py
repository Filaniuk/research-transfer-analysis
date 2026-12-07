OVERVIEW_TASK = """Write page 1 of a German research report about the project described in the documents below, from
the documents, the fact sheet and the project page only.

The project page is the project's own source and outranks the documents and the fact sheet: its project lead
(e.g. 'Projektleitung'), its period (e.g. 'Laufzeit'), its institutions and faculties, its funding and every partner
it lists go into the page as written there, even when the documents say otherwise or name other people.

- title: the project's short name or acronym as written, at most 5 words, e.g. 'AInspect2Twin'; never the long
  official name.
- subtitle: the essence of the project in 5 to 7 words, a phrase, not a sentence; never about this report.
- period: the project duration as 'MM/YYYY – MM/YYYY', from the project page if it states one, null if not stated.
- kpis: at most 2 organisational figures of the project, e.g. its funding or budget, or the number of pilot sites or
  test structures, each with the figure exactly as written in the sources; never estimate, round or compute. Never
  research results or measurements (accuracies, detected objects, test figures), never counts of results such as
  publications, never dates, durations or levels like TRL, and never counts of the people or institutions: the page
  counts those itself. label: what the figure is, in 1 to 3 words, e.g. 'Förderung'; never the figure itself. Each
  figure once, even if two sources name it differently. source: document name and page, or the URL.
- leads, researchers, institutions: as described in the answer schema. Every author of the project's papers and
  presentations who does not lead the project is a researcher: go through every author line, e.g. 'Hoegner, L¹,
  Dalvi, VG², Fröhlich, D²', and every team list or slide, and list each name in it. Only people and institutions that take part in this
  project, never ones only thanked, cited or consulted, never those of other projects the documents mention.
  Give each person's institution, their job there (e.g. 'Professor für Geoinformation', never their project role)
  and their email as written in the sources. Write each name as the sources do; never complete an initial to a first
  name: the author line 'Fröhlich, D.' gives 'D. Fröhlich'.
  institutions: the universities and companies that take part, coordinator first, then the funders, each with the
  faculties, departments or institutes that take part as the sources name them; every partner the project page
  lists, however many; description: what the institution does in general, in at most 5 words, never its project role.
  The institution whose page the project page is, e.g. a university listing its own project, takes part too.
- All text in German.

# Project page
{page}

# Project fact sheet
{profile}

# Documents
{documents}"""

PARTICIPANTS_TASK = """Find everyone who takes part in the research project "{project}" and every body that funds it,
for a German research report. The project page and the fact sheet below are the starting points; search the web for what
they lack. The project page is the project's own source: take its project lead, its institutions and every partner it
lists first and completely.

- leads: the people who lead the project, first the lead the project page names (e.g. 'Projektleitung').
- researchers: the scientific staff, doctoral students and other people who work on the project, e.g. the authors of
  its papers and presentations. Never the leads. One entry per person with that person's one institution, never several
  names or institutions in one entry.
- institutions: the universities and companies that take part, the funders and sponsors (a body that finances the
  project counts, even if it appears only on the project page), and for each university or company the faculties,
  departments, institutes or chairs that take part, as the sources name them. coordinator first, then partners, then
  funders; description: what the institution does in general, in at most 5 words, never its project role.
- Give each person's institution and their job there, never their role in the project. Write each name as the
  sources do; never complete an initial to a first name unless a source gives it.
- Only people and institutions that take part in or fund this project, never ones only thanked, cited or consulted,
  never those of other projects. Only what the project page, the documents or the search results state; never your own
  knowledge. All text in German.

# Project fact sheet
{profile}

# Project page {url}
{page}"""

TEAM_TASK = """List every person the documents below name as working on the research project "{project}".

- Go through every author line of its papers and presentations, e.g. 'Hoegner, L¹, Dalvi, VG², Fröhlich, D²' gives
  three people, every team list or slide and every contact person, and list each name once.
- Write each name as the documents do; never complete an initial to a first name: 'Fröhlich, D.' gives 'D. Fröhlich'.
- Give their institution, their job there (never their project role) and their email if the documents state them.
- Only natural persons; never people only cited or thanked, never those of other projects and never the authors of
  papers by others or the staff of other companies. If there is no one, give an empty list, never a sentence.

# Documents
{documents}"""

STAFF_TASK = """Find the scientific staff who work on the research project "{project}", for a German research report:
research associates (wissenschaftliche Mitarbeitende), doctoral students and engineers at each institution below.

# Institutions that take part, with their units
{institutions}

- Look at the project page, the author lists of the project's papers, reports and talks, which name many of its
  people, the project pages and team pages of each institution and unit above, and the staff and group pages of the
  project leads ({leads}). Search for each institution on its own; list every person you find, many institutions
  have several.
- Only people a source names together with this project, e.g. as its staff or as authors of its papers; never people
  who only work in the same institute or group, never the leads themselves and never your own knowledge.
- Each name as the source writes it; institution: always one of the institutions above, as written there, the one the
  source gives for them; leave out a job or email no source shows.

# Project page {url}
{page}"""

RESEARCHERS_TASK = """People found as researchers for a German report about the research project "{project}", each with
passages of the sources that name them, also by initial. Find the entries to leave out, judging from the passages alone:

- an entry that is no person's name;
- someone with another occupation, e.g. a journalist or book author;
- someone every passage only cites, thanks or mentions, e.g. as the inventor of a technology or the author of a listed
  reference.
- Keep everyone one passage shows as scientific staff, doctoral student or engineer, as an author of one of the
  project's papers, reports, talks or blog posts, or as writing about the project for a listed partner; also when you
  are unsure.

numbers: the numbers of the entries to leave out.

{people}"""

CONTACT_TASK = """Find the contact of {who} for a German research report about the research project "{project}".
Search for it{linkedin} and read the pages you find in full.

- email: {email}, exactly as written on a page you read; null if no page shows it. source: the address of that page.
- page: {page}
- institution: {institution}
- Never guess an email address or build one from a name pattern; an empty field is better than a wrong one."""

PERSON_CONTACT = {
    "email": "their own work email address, never a general, office or another person's address",
    "page": "their own profile or staff page at their institution, never a team list, news item or publication, exactly"
    " as found; null if there is none.",
    "linkedin": " and for their LinkedIn profile",
    "institution": "the one of these at which a page about them says they work, never taken from their co-authors;"
    " null if none says so: ",
}

INSTITUTION_CONTACT = {
    "email": "its general contact address, e.g. info@, kontakt@ or post@, never that of a unit, project or person, nor"
    " of another organisation such as its foundation or a company of a similar name",
    "page": "the start page of its own website, never that of its foundation, a subsidiary, another institution with a"
    " similar name, the city it is in or a news site; if you found only other pages of that website, its start page,"
    " also when they are only pages of its institutes or services on a subdomain, e.g. https://www.hm.edu for"
    " https://sport.hm.edu/kontakt; null only if you found no page of its own website.",
    "linkedin": "",
    "institution": "null",
}

PARTNERS_TASK = """Find every institution that takes part in the research project "{project}", for a German research
report: universities, research institutes, companies, public bodies and funders that work on, fund or provide pilot
sites for it. Known so far: {known}.

- Search for the project with partner, cooperation, consortium and funding, and look at its project page and news.
- Only institutions a source names as taking part in or funding this project; never ones only thanked for advice,
  cited or of other projects, never the agency that only administers a ministry's funding, e.g. VDI/VDE-IT, and never
  your own knowledge. An empty list if there are no more.
- description: what the institution does in general, in at most 5 words, never its project role. role: 'coordinator',
  'partner' or 'funder'. units: its faculties or institutes that take part, as the sources name them.

# Project page {url}
{page}"""
