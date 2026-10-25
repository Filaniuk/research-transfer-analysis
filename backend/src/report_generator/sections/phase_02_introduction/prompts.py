INTRODUCTION_TASK = """Fill section 02 "Projekteinführung" of a German research report about the project "{title}"
({subtitle}, duration {period}). The report is for a general audience, not for experts: short, plain German, no
long paragraphs.

- summary: what the project is about in 1 or 2 short sentences, at most 30 words in total.
- logic: the problem, the approach and the goal, each one phrase of at most 12 words.
- status: the current state in 1 or 2 short sentences, at most 30 words in total. If the sources state no results
  yet, say so.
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
  first page: {kpis}. Search the web only for what the fact sheet and the documents lack.

# Project fact sheet
{profile}

# Documents
{documents}"""

OUTPUTS_TASK = """Find what the project "{title}" ({subtitle}, duration {period}) has produced or will deliver, for a
German research report for a general audience.

- outputs: the 2 to 4 kinds of results that best represent this project, in its own terms. Every project produces
  something different: publications, datasets, software, prototypes, benchmarks, patents, standards, formulas,
  statistics, demonstrations, trained people or anything else it states. Each: label: what kind in 1 to 3 plain
  German words; planned: true if not achieved yet; items: every single result of this kind, one entry each, with its
  short name exactly as written in the sources, never translated (at most 4 words), url: its own page at the publisher, the DOI, the
  repository, the dataset or the demo (never an aggregator or a listing site), or none if it has no page of its own,
  and year: the year it was published or released.
- Only what this project produced itself during its duration. A dataset, tool or work of others that the project only
  uses, or anything from before the project started, is not a result of it.
- Count by listing: start with the outputs in the fact sheet, then search for each kind, e.g. publication lists,
  repositories, dataset pages, the project's and the institutions' web pages, and list every item that belongs to this
  project, each once. Never merge several items into one entry. Leave out a kind without a single named item.
- If the project has ended, list only results that were achieved.
- Only facts from the documents or search results, never your own knowledge; URLs exactly as they appear there.

# Project fact sheet
{profile}

# Documents
{documents}"""
