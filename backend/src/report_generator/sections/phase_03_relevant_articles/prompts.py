ARTICLES_TASK = """Find the scientific articles most relevant for the research project "{title}" ({subtitle}), for a
German research report for a general audience: papers, theses, standards or reports by other researchers that the
project can build on, compare itself with or learn from.

- articles: the 4 to 6 most relevant, most relevant first. Each: relevance ('very_high', 'high' or 'medium'), title
  exactly as published, year, why: one plain German sentence of at most 20 words on why it is useful for this project,
  authors: the main authors as written, at most 3, and url: its page at the publisher, the DOI, arXiv or a repository.
- Never articles by the project's own people or the project's own publications. The project's people: {people}.
- Search for the project's core topics and methods; the references in the documents are good starting points, but
  every article needs a search result with its own page. Prefer peer-reviewed and recent ones.
- Only articles you found in the search results, never your own knowledge; titles and URLs exactly as they appear there.

# Project fact sheet
{profile}

# Documents
{documents}"""
