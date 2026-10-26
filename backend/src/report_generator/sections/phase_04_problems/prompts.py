PROBLEMS_TASK = """Read the documents of the research project "{title}" ({subtitle}) and find its most important
problems, for a German report read by a general audience and the project leads.

- problems: the 3 to 6 most essential problems the project has met or still has in its work, as the documents show
  them, e.g. a tool, device or data format that does not fit the project's approach, too little or too poor data,
  methods that fail in real conditions, measurements that are not precise enough. Each with its own cause: problems
  with the same cause, e.g. too few training images behind several recognition errors, are one problem. Spread them
  over the project: at most 2 per project step, together covering every step where the documents report a problem.
  Never budget, schedule, staff, funding or project management.
  - title: 2 to 5 everyday German words, e.g. 'Formate passen nicht zusammen'.
  - impact: why it is a problem and what it affects in the project, one plain sentence of at most 20 words.
  - severity: how much it threatens the project's goal: 5 blocks it, 4 strongly limits the results, 3 noticeably
    limits them, 2 slows the work, 1 minor.
  - step: the number of the project step below it affects most; null if it affects the whole project.
  - evidence: words copied verbatim from the documents that show the problem.
  - status: 'solved' if the documents show the project solved it completely, 'partial' if only in part, 'open' if not.
  - reason: why it is solved, what is still missing if only partly solved, or why it is still open, at most 15
    words, e.g. 'Die Halterung hilft am Boden, bei Drohnenflügen bleibt ein Versatz.'
  - done: for 'solved' and 'partial', how the project solved it in at most 20 words; done_quote: words copied
    verbatim from the documents that show it; approach: that solution's approach in 1 to 4 plain German words, e.g.
    'Feste Kamerahalterung'. All three empty for 'open'.
- risks: 2 to 4 difficulties that do not exist yet but will likely come as the project goes on or when its results
  are used, e.g. with more structures, other materials, other users or larger amounts of data. Each about something
  different from every problem above, never the same difficulty in the future.
  - title and impact as above; severity: how much it would threaten the goal if it happens, on the same scale.
  - step: the number of the project step below it would affect; null if it affects the whole project.
  - basis: words copied verbatim from the documents about the planned work or plan it comes from.
- Plain German a 15-year-old understands: describe what something does instead of naming it, no abbreviations, no
  English terms, no jargon. Where a technical term cannot be avoided, use it and add it to the glossary with a plain
  explanation of at most 12 words; at most 3 terms.
- Only what the documents show, never your own knowledge.

# Project logic
Problem: {problem}
Approach: {approach}
Goal: {goal}

# Project steps
{steps}

# Documents
{documents}"""

ADVICE_TASK = """Find how the research project "{title}" ({subtitle}) can solve each problem and prevent each risk
below, for a German report read by a general audience and the project leads.

- advice: one per entry; key: its key below, e.g. 'P1' or 'R2'.
  - suggestion: the next thing this project should do, at most 25 words in plain German. Specific to this project:
    name the part of its work it changes and what exactly to do, e.g. 'Bei jedem Drohnenflug drei markierte Punkte
    am Pfeiler mitfotografieren, damit Bilder und Scan genau übereinanderpassen.' For a problem with a current
    approach, go beyond it and solve what is still missing; never repeat the current approach.
  - approach: the core of the solution in 1 to 4 plain German words, e.g. 'Markierte Punkte am Bauwerk',
    'Umwandler für Datenformate'; no English terms.
  - source and url: a search result that shows this practice works, with who reports it, e.g. 'BASt 2023'; null if
    none was found. Only peer-reviewed studies, universities, public agencies, standards bodies and technical
    guidelines; never company websites, product pages, blogs, news, forums, videos, preprints or code repositories,
    never a publication of this project or of its people ({people}).
- Search for proven solutions, about one search per entry.
- Plain German a 15-year-old understands: describe what something does instead of naming it, no abbreviations, no
  English terms, no jargon. Where a technical term cannot be avoided, use it and add it to the glossary with a plain
  explanation of at most 12 words; at most 3 terms.

# Project logic
Problem: {problem}
Approach: {approach}
Goal: {goal}

# Project steps
{steps}

# Problems
{problems}

# Risks
{risks}"""
