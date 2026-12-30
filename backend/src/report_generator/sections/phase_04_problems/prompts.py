PROBLEMS_TASK = """Find the real problems of the research project "{title}" ({subtitle}, duration {period}): the
obstacles it met in its own work, how it overcame them and what is still open, for a German report read by a general
audience and the project leads. {tense} Be fair: a problem the project solved counts as much as an open one.

- problems: the problems of this project's work that the sources state, at most 13, the most important first. Only
  what a source states as a difficulty of this project or of one of its results: an obstacle its publications or
  reports name and say how they overcame it, e.g. no data on how cyclists cross junctions, so the project recorded
  its own; a limitation, failure or unsolved point they report, e.g. a method that works only with a standing camera.
  Go through what the sources about the whole project report (its final report, the partners' pages and articles
  about its results) and through each of its results listed below: what was missing or did not work before it, as a
  source says, and how the result solved it; each such obstacle is a solved problem, e.g. the final report says
  benchmarks had too few pedestrians, so the project recorded its own dataset. Only technical and research problems
  of the project's methods, data, systems and results; never organisational, legal, regulatory, market or cost
  matters, never budget, schedule, staff, funding or project management, never computing power, training time or
  hardware. Never what the project found out about others' systems, never general challenges of the research field
  that no source ties to this project's work, never your own guess of what could be hard. Problems with the same
  cause are one problem, also when the sources describe the cause and its consequence apart, e.g. scanner and camera
  without hardware synchronisation and a time offset that can only be corrected afterwards are one problem; each
  problem has a cause of its own. At most 4 per project step and at most 3 open or partly
  solved ones from one source. Fewer is fine; list none if the sources state none.
  - title: 2 to 5 everyday German words, e.g. 'Keine Daten zu Radfahrern'.
  - impact: why it is a problem and what it affects in the project, one plain sentence of at most 20 words.
  - severity: how much it threatened the project's goal: 5 blocks it, 4 strongly limits the results, 3 noticeably
    limits them, 2 slows the work, 1 minor.
  - step: the number of the project step below it affects most; null if it affects the whole project.
  - evidence: one passage of one source that shows the problem, copied character for character in the source's
    language, without quotation marks, '…' or a page reference; found_in: that document's name or that page's URL,
    exactly as given below.
  - status: 'solved' if the sources show the project solved it, 'partial' if a source names what still remains,
    'open' if the sources show it unsolved.
  - reason: why it is solved, what still remains, or why it is open, at most 15 words, never what done says already,
    e.g. 'Die Halterung hilft am Boden, bei Drohnenflügen bleibt ein Versatz.'
  - done: for 'solved' and 'partial', how the project solved it in at most 20 words; done_quote: one passage
    that shows it, copied like evidence; approach: that solution's approach in 1 to 4 plain German words, e.g.
    'Eigene Aufnahmen von Radfahrern'. All three empty for 'open'.
- Sources are the documents, the pages of the project's results below and what you find. Search for what the project
  reports about its difficulties and how it solved them: its final report or presentation, the papers' pages (their
  abstracts, limitations, conclusions and future work), its partners' project pages and articles about it. Read the
  pages that report them in full.
- Plain German a 15-year-old understands: describe what something does instead of naming it, no abbreviations, no
  jargon. Where a technical term cannot be avoided, use it and add it to the glossary with a plain explanation of at
  most 12 words; at most 3 terms.
- Quotes are never translated: evidence and done_quote stay in the source's own language, e.g. English from an
  English paper, while every other field is German. A translated quote cannot be checked and drops the problem.
- Only what the sources show, never your own knowledge.

# Project logic
Problem: {problem}
Approach: {approach}
Goal: {goal}

# Project steps
{steps}

# Project fact sheet
{profile}

# Results of the project
{outputs}

# Documents
{documents}

# Pages of the project's results
{pages}"""

PAST = """The project has ended: write in the past tense. An ended project has solved the obstacles its results
overcame, so most of its problems are usually solved; list each one its results and reports show. 'open' means a
source states it stayed unsolved when the project ended. Be fair: also an ended project leaves some problems only
partly solved or open, e.g. a limitation, a method that works only under some conditions or future work its reports
name; list those too as 'partial' or 'open'."""
PRESENT = """The project is running: write in the present tense. A running project has usually solved some obstacles
and still has more open ones; list both as the sources show them."""
PAST_RISKS = "The project has ended: the difficulties are those its methods and results still have after it."
PRESENT_RISKS = "The project is running: the difficulties may come in its remaining work or with its results."

ORIGINAL_TASK = """The quote below is not found word for word in its source; it may be translated or reworded. Copy
from the source the one passage that says the same, character for character in the source's own language, without
quotation marks, '…' or a page reference. Leave it empty if the source does not say it.

# Quote
{quote}

# Source: {name}
{text}"""

REVIEW_TASK = """Problems of the research project "{title}" with their status, and the sources they come from. For
each problem, judge from the sources alone whether its status must change to partly solved. Keep the status unless a
source states it plainly; most problems keep theirs, and when in doubt, partial is false.
- a solved problem is partly solved only if a source states that this very solution still misses a named part, e.g.
  the dataset covers daylight only. A small remaining error, a general limitation of the method, future work that
  could improve it or a different problem do not count.
- an open problem is partly solved only if a source states that the project already solved a named part of this
  very problem, e.g. it works with standing cameras but not yet with moving ones. The project's method itself,
  training or implementing a model, naming, measuring or analysing the problem do not count.
- items: one per problem; key: its key, e.g. 'P1'; partial: true only then, else false and reason, done, approach and
  quote empty.
  - same_as: compare the problem with every earlier one in the list: the key of the earlier one if a reader would ask
    why both are listed, else empty. So it is when one is the consequence of the other, e.g. 'P2' for a P5
    'Zeitversatz nur nachträglich korrigierbar' when P2 is 'Keine Hardware-Synchronisation'; or when this problem asks
    whether the solution of the earlier one works or is good enough, e.g. 'P1' for a P4 'Genauigkeit der schnellen
    Rechnung unklar' when P1 is 'Rechnung zu langsam' and a faster one replaces it. Problems that only share a step or
    a topic are not the same.
  - reason: what still remains, at most 15 words in plain German.
  - done and approach: for an open problem only, what the project already did, at most 20 words, and that approach in
    1 to 4 plain German words.
  - quote: one passage of one source that shows the other half (what remains, or what the project did), copied
    character for character in the source's language, never translated, without quotation marks, '…' or a page
    reference.

# Problems
{problems}

# Sources
{sources}"""

RISKS_TASK = """Find the possible difficulties that remain for the research project "{title}" ({subtitle}, duration
{period}) and its results, for a German report read by a general audience and the project leads. {tense}

- risks: at most 4, only the most likely and most important; fewer or none is fine when the sources show no more.
  Technical difficulties a source names for one of the project's own methods, systems or results
  when it is developed further or used, with the concrete technical cause the source gives, e.g. drivers misread
  the display when the vehicle switches between automated and manual driving, or a pose method trained on daylight
  images fails at night. Only the research and technology of the project; never organisational, legal, regulatory,
  approval, market, cost or acceptance matters, never general robustness or safety in the real world without a
  concrete technical cause of this project's work, never the general motivation of a paper, never your own guess.
  Never the topic of one of the problems below again, not even with another passage or as a future risk, e.g. no
  risk about information overload when a problem is about too many displays; never an obstacle the sources say the
  project solved. List none if the sources name none.
  - title: 2 to 5 everyday German words; impact: what it would affect, one plain sentence of at most 20 words.
  - severity: how much it would threaten the use of the results: 5 blocks it, 4 strongly limits it, 3 noticeably
    limits it, 2 slows it, 1 minor.
  - step: the number of the project step below it would affect; null if it affects the whole project.
  - basis: one passage of one source that points to it, copied character for character in the source's language,
    never translated, without quotation marks, '…' or a page reference; found_in: that document's name or that
    page's URL.
- Search for what the project's papers, final report and partners say about the technical limits of its methods,
  systems and results and about their future work. Read the pages that report them in full.
- The basis is never translated: it stays in the source's own language, e.g. English from an English paper, while
  every other field is German. A translated basis cannot be checked and drops the difficulty.
- Plain German a 15-year-old understands; where a technical term cannot be avoided, add it to the glossary with a
  plain explanation of at most 12 words; at most 3 terms.
- Only what the sources show, never your own knowledge.

# Project logic
Problem: {problem}
Approach: {approach}
Goal: {goal}

# Project steps
{steps}

# Project fact sheet
{profile}

# Problems, never again as a risk
{problems}

# Pages of the project's results
{pages}"""

ADVICE_TASK = """Find how the research project "{title}" ({subtitle}) can solve each problem and prevent each risk
below, for a German report read by a general audience and the project leads.

- advice: one per entry; key: its key below, e.g. 'P1' or 'R2'.
  - suggestion: the next thing this project, or for an ended project its follow-up work, should do, at most 25 words
    in plain German. Specific to this project:
    name the part of its work it changes and what exactly to do, e.g. 'Bei jedem Drohnenflug drei markierte Punkte
    am Pfeiler mitfotografieren, damit Bilder und Scan genau übereinanderpassen.' For a problem with a current
    approach, go beyond it and solve what is still missing; never repeat the current approach. Never propose the
    project's own results ({results}): what others found or practise.
  - approach: the core of the solution in 1 to 4 plain German words, e.g. 'Markierte Punkte am Bauwerk',
    'Umwandler für Datenformate'; no English terms.
  - source and url: a search result that shows this practice works for the same kind of problem and setting, with
    who reports it, the authors or the institution and the year, e.g. 'Müller et al. 2023' or 'BASt 2023', never a
    publisher alone, a title or an address; url: the page's address, exactly as found; both null if none was found.
    Only peer-reviewed studies, universities, public agencies, standards bodies and technical guidelines; never company websites or documentation, product pages, blogs, news, forums,
    videos, preprints or code repositories, never a publication of this project or of its people ({people}).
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
