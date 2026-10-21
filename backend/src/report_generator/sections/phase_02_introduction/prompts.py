INTRODUCTION_TASK = """Fill three figures for section 02 "Projekteinführung" of a German research report about the
project "{title}" ({subtitle}, duration {period}). Short phrases only, never full paragraphs; all text in German.

- logic: situation, approach, goal and status, each one phrase of at most 12 words. If the sources state no results
  yet, say so in the status.
- milestones: at most 4 dated milestones within the duration, 'MM/YYYY' and at most 5 words each.
- areas: exactly 3 work areas of the project (at most 3 words), each with at most 3 topics (at most 4 words each).
- sources: 'file.pdf, S. 3' for the documents, the bare URL for the web.
- Only facts from the documents or search results, never your own knowledge. Do not repeat these figures from the
  first page: {kpis}. Search the web only for what the documents lack.

# Documents
{documents}"""
