INTRODUCTION_TASK = """Fill section 02 "Projekteinführung" of a German research report about the project "{title}"
({subtitle}, duration {period}). The report is for a general audience, not for experts: short, plain German, no
long paragraphs.

- summary: what the project is about in 1 or 2 short sentences.
- logic: the problem, the approach and the goal, each one phrase of at most 12 words.
- status: the current state in 1 or 2 short sentences. If the sources state no results yet, say so.
- steps: the most important steps in the order the project works, so a reader sees how the parts connect; 2 to 6
  depending on the size of the project, fewer is better. title: what happens
  in at most 4 words; text: one plain sentence on what happens and why, at most 20 words; technologies: at most 4
  concrete technologies used in that step (software, devices, methods) with their real names exactly as written in
  the sources, e.g. 'CARLA' or 'Vicon'. Never generic words such as 'Sprachmodell' or 'Software'; rather leave the
  list empty.
- beneficiaries: the 3 groups that profit most from the results, 1 to 3 words each, and what they gain in at most 8
  words.
- Plain language in every text except technologies: describe what something does instead of naming it; avoid
  abbreviations and jargon such as model names or technical methods. Where a technical term cannot be avoided, use
  it and add it to the glossary with a plain explanation of at most 12 words; at most 5 terms.
- Only facts from the documents or search results, never your own knowledge. Do not repeat these figures from the
  first page: {kpis}. Search the web only for what the documents lack.

# Documents
{documents}"""

TIMELINE_TASK = """Find when the projects in the documents below started, for the timeline of a German research report
about "{title}" (duration {period}).

- starts: every project the documents are about, the main project first, at most 5: the month it started as
  'MM/YYYY', its name as written (at most 4 words) and quote: the sentence from the documents or search results that
  states this start, copied verbatim. If the documents are about one project only, give only that one.
- Publications, datasets, benchmarks, software and demonstrations are results of a project, not projects.
- Take start dates from the documents; search the web for the missing ones, e.g. the project's own page, the funding
  body or the participating institutions.
- sure: true only if every start month you give is stated in a source you quote. If you are unsure about any date,
  set it to false: then no timeline is shown, which is better than a wrong one.
- Only facts from the documents or search results; leave out a project whose start month you cannot find.

# Documents
{documents}"""

OUTPUTS_TASK = """Find what the project "{title}" ({subtitle}, duration {period}) has produced or will deliver, for a
German research report for a general audience.

- outputs: the 2 to 4 kinds of results that best represent this project, in its own terms. Every project produces
  something different: publications, datasets, software, prototypes, benchmarks, patents, standards, formulas,
  statistics, demonstrations, trained people or anything else it states. Each: label: what kind in 1 to 3 plain
  German words; planned: true if not achieved yet; items: every single result of this kind, one entry each, with its
  short name as written in the sources (at most 4 words) and url: its own page (paper, repository, dataset or demo
  page), or none if it has no page of its own.
- Count by listing: search for each kind, e.g. publication lists, repositories, dataset pages, the project's and the
  institutions' web pages, and list every item that belongs to this project, each once. Never merge several items
  into one entry. Leave out a kind without a single named item.
- If the project has ended, list only results that were achieved.
- website: the project's own web page, or its page at a participating institution such as the lab's project page;
  spend a search on it.
- Only facts from the documents or search results, never your own knowledge; URLs exactly as they appear there.

# Documents
{documents}"""
