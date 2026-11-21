INTRODUCTION_TASK = """Fill section 02 "Projekteinführung" of a German research report about the project "{title}"
({subtitle}, duration {period}). The report is for a general audience, not for experts: short, plain German, no
long paragraphs. {tense} Write about the project in the third person, never 'wir'. No links or source references in
the texts.

- summary: what the project is about in 1 or 2 short sentences, at most 30 words in total.
- logic: the problem, the approach and the goal, each one phrase of at most 12 words; the approach names the core idea
  of how the project works, as the sources describe it, not a general phrase.
- status: the current state and the main results the sources state, in 1 or 2 short sentences, at most 40 words in
  total. If the sources state no results yet, say so.
- steps: the most important steps in the order the project works, so a reader sees how the parts connect; 2 to 6
  depending on the size of the project, fewer is better. title: what happens in at most 4 words; text: one plain
  sentence on what happens and why, at most 20 words, only what the sources say about that step; where something
  was tested or shown, name only the place the sources give (a test site, a simulator, a lab or city traffic) and
  never turn one into another: 'realistic' is 'realitätsnah', never 'real'. technologies: at most 4 technologies used in that step: the named tools a reader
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

PAST = "The project has ended: write summary, status and steps in the past tense."
PRESENT = "The project is running: write in the present tense."

OUTPUTS_TASK = """Find what the project "{title}" ({subtitle}, duration {period}) has produced or will deliver, for a
German research report for a general audience: the results of the whole project, from all its partners, not only of
one institution.
Team of the host institution: {team}

- items: every single result of the project, one entry each, with its kind:
  - publications: papers, articles and theses about the work of this project, by any of its partners; name: the full
    title exactly as on its page; url: its own page at the publisher, the DOI or arXiv.
  - datasets: data the project collected or released; url: the dataset's own page or download page.
  - software: code the project released; url: its repository.
  - prototypes: vehicles, devices, demonstrators or platforms the project built.
  - awards: prizes the project's work received; url: the page of the prize that names it.
  - patents: patents filed for the project's work.
  For every kind but publications: name: its own name exactly as in the sources, without words for its kind, e.g.
  'HABIT', not 'HABIT dataset' or 'HABIT benchmark repository'; if it has none, the words the sources use for it;
  about: what it is, a plain German phrase of at most 8 words without its name, e.g. 'Sensorfahrrad für
  Datenaufnahmen'; if one result is listed under two kinds, e.g. as data and as code, each about says which part it
  is, e.g. 'Bewegungsdaten für Fußgängertests' and 'Code des Benchmarks für CARLA'; url: its own page, or none. Never use the page of a report, press release, news item or list about the whole project as the url
  of a single result.
  year: the year it was published or released; planned: true if not achieved yet.
- Only what this project produced itself during its duration. A dataset, tool or work of others that the project only
  uses, anything from before the project started, events, films, press releases and reports about the project are not
  results of it.
- Count by listing: first list every result the fact sheet and the documents name, each as its own entry; then search
  for each kind, above all datasets, software, prototypes and awards, and the team's own publications: dataset pages,
  repositories, the team's publication lists and award pages, and read them in full. The project's publication list
  is read separately, so do not copy it. List every item that belongs to this project, each once, up to 12 of each
  kind, the most recent first. Never merge several items into one entry.
- If the project has ended, list only results that were achieved.
- Only facts from the documents or search results, never your own knowledge; URLs exactly as they appear there.

# Project fact sheet
{profile}

# Documents
{documents}"""

LISTS_TASK = """A part of a publication list that may hold publications of the project "{title}".

- papers: every publication of this project in it, one entry each, in the order of the list; there may be many, list
  all of them. On a list of the project itself every entry; on a list of an institution only the entries it marks as
  belonging to this project. title: the full title exactly as written; url: the link given with it to the paper
  itself (publisher, DOI, arXiv or PDF), exactly as written, or none; year: the year given with it.

{pages}"""

CHECK_TASK = """Results of the project "{title}" and the beginning of the page each one links to. For every result,
judge from its page alone:
- own_page: true only if the page is about this very result and fits its kind: a publication's page at the
  publisher, DOI or arXiv; a dataset's page; software's repository; a prototype's or award's own page. False for a
  report, press release, news item or list about the whole project or several results, a repository for a dataset or
  a paper, and a page about something else.
- by_others: true only if the page shows that others made the result and the project only uses it.
- about: for every kind but publications, if own_page: what the result is and what it is for, as the page shows it,
  a plain, correct German phrase of at most 8 words with a noun for what it is, without its name, e.g. 'Drohnendaten
  von Kreuzungen für die Bewegungsvorhersage'; for software what the code does, for a dataset what data it holds;
  otherwise empty.

{results}"""
