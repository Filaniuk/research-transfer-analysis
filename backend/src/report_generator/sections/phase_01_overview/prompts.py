OVERVIEW_TASK = """Write page 1 of a German research report about the project described in the documents below.

- subtitle: the essence of the project in 5 to 7 words, a phrase, not a sentence; never about this report.
- kpis: 3 to 5 performance indicators of this project, numbers only: e.g. funding, number of partners, publications,
  team members, prototypes, participants. Never dates, durations, states or levels like TRL. Only numbers stated in the
  documents or search results, exactly as written; never estimate, round or compute. source: document name and page,
  or the URL.
- period: the project duration as 'MM/YYYY – MM/YYYY', null if not stated.
- leads: only natural persons who lead the project, with their institution and position; null if not stated.
- institutions: the universities and companies participating in this project (not in other projects the documents
  mention), coordinator first, at most 9; coordinator: true only for the institution the sources name as coordinator,
  false for all if none is named; description: what the institution does in general, its field, in at most 5 words,
  never its role in the project (not 'Projektpartner').
- Search the web only for what the documents lack, e.g. funding, duration, leads or partners.
- All text in German.

# Documents
{documents}"""

KPI_TASK = """Find 3 to 5 performance indicators of the project "{project}", numbers only: e.g. total budget, EU
funding, number of partners, countries, publications, team members, prototypes. Never dates, durations, states or
levels like TRL. Use the material below and the web; only numbers stated there, exactly as written, never estimated or
computed. All labels in German.

# Material
{material}"""

PERSON_TASK = """Find the official email address and the LinkedIn profile of {name}, who leads the project "{project}".
Also give the one institution (university or company) they lead it from and their position there. Prefer the official
staff or project page. Return null for anything the search results do not show; never construct an email address and
never pick a profile of a different person with the same name."""

INSTITUTION_TASK = """Find the official LinkedIn page and a general contact email of the organization "{name}", a
partner in the project "{project}". Return null for anything the search results do not show; never construct an email
address."""
