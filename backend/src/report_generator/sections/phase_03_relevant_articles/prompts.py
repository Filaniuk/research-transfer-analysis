ARTICLES_TASK = """Find the scientific articles most relevant for the research project "{title}" ({subtitle}), for a
German research report for a general audience: papers, theses, standards or reports by other researchers that the
project can build on, compare itself with or learn from.

- picks: the 9 or 10 most relevant articles in article_1 to article_10, most relevant first, spread over the project's
  core topics below, at most 3 on the same topic. Each: relevance ('very_high', 'high' or 'medium'), title exactly as
  published, year: as the article itself states it (title page or journal line), never an upload or crawl date, why:
  one plain German sentence of at most 20 words on what the article shows, as its search result describes it, and
  what that helps with in a project like this one, e.g. 'Zeigt, wie sich Risse auf Fotos erkennen lassen; hilft, die
  eigene Erkennung zu vergleichen.'; never the project's name, and never that the article or the project already uses
  the other; no abbreviations or tool names a reader without training does not know; never a subject it does not cover
  (a paper on human motion is not one on pedestrians), and url: its page at the publisher, the DOI, arXiv or a repository.
- The project's core topics, its steps with their technologies: {topics}. Search for each of them.
- Never articles by the project's own people or about the project's own results. The project's people: {people}. Its
  own results: {ours}.
- The references in the documents are good starting points, but every article needs a search result with its own
  page. Prefer peer-reviewed and recent ones; a thesis only if no peer-reviewed article covers its topic.
- Only articles you found in the search results, never your own knowledge; titles and URLs exactly as they appear there.
  An article without a search result of its own is removed: search again for its topic instead.

# Project fact sheet
{profile}

# Documents
{documents}"""
