OVERVIEW_TASK = """Write page 1 of a German research report about the project described in the documents below.

- title: the project's short name or acronym as written, at most 5 words, e.g. 'AInspect2Twin'; never the long
  official name.
- subtitle: the essence of the project in 5 to 7 words, a phrase, not a sentence; never about this report.
- kpis: 3 to 5 performance indicators of this project that a general reader understands at a glance, numbers only:
  e.g. funding, number of partners, team members, participants, countries. Never technical counts such as material
  domains, test structures or model parameters. Never counts of results such as publications, software, prototypes or datasets:
  section 02 lists those. Never dates, durations, states or levels like TRL. Only numbers stated in the documents or
  search results, exactly as written; never estimate, round or compute. source: document name and page, or the URL.
- period: the project duration as 'MM/YYYY – MM/YYYY', null if not stated.
- leads: only natural persons who lead the project, with their institution and position: their job there, e.g.
  'Professor für Geoinformation', never their role in the project such as 'Projektleiter'.
- institutions: the universities and companies participating in this project (not in other projects the documents
  mention, and never ones only thanked or consulted), coordinator first, at most 9; coordinator: true only for the institution the sources name as coordinator,
  false for all if none is named; description: what the institution does in general, its field, in at most 5 words,
  never its role in the project (not 'Projektpartner').
- Search the web only for what the fact sheet and the documents lack, e.g. funding, duration, leads or partners.
- All text in German.

# Project fact sheet
{profile}

# Documents
{documents}"""

KPI_TASK = """Find 3 to 5 performance indicators of the project "{project}" that a general reader understands at a
glance, numbers only: e.g. total budget, EU funding, number of partners, countries, team members, participants. Never
technical counts such as material domains, test structures or model parameters, never counts of results such as
publications, software or prototypes, and never dates, durations, states or levels like TRL. Use the material below and the web; only numbers stated there, exactly as written, never estimated or
computed. All labels in German.

# Material
{material}"""

PERSON_TASK = """Find the official email address, the LinkedIn profile and the official staff or contact page of
{name} ({institution}), who leads the project "{project}". Search for the person with their institution, e.g.
"{name} {institution}", not with the project name: staff and contact pages rarely mention projects. Also give the one
institution (university or company) they lead it from and their job there, e.g. 'Professor für Geoinformation', never
their role in the project. Prefer the official staff or project page. Return null for anything the search results do
not show; never construct an email address and never pick a profile of a different person with the same name."""

INSTITUTION_TASK = """Find a general contact email of the organization "{name}", a partner in the project
"{project}", e.g. on its contact or imprint page. Return null for anything the search results do not show; never construct an email
address."""
