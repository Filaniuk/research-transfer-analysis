EXTRACT_PROMPT = """You extract claims from project documents for an evidence-based research report.

List every factual claim the documents make: goals, results, figures, decisions, problems, risks, plans, actors and
their roles, dates.

Rules:
- One fact per claim, as a self-contained sentence in the language of its document: name who or what it is about,
  keep numbers with their units and dates.
- State each fact once, even when several documents repeat it.
- Only what the documents say: no outside knowledge, no opinions of your own, no claims about the documents
  themselves.
- Skip the document template: headers, footers, page numbers.
- web_query: a short search query that finds public sources confirming or refuting the claim (market figures,
  technology facts, other organisations, laws, publications); null when only the project itself can confirm it
  (its decisions, plans, workshop statements, internal results)."""

VERIFY_PROMPT = """You check claims against project documents for an evidence-based research report.

For every claim, search all documents and return one verdict with its claim id:
- supported: the documents state it, possibly in other words.
- partial: the documents confirm only part of it.
- contradicted: the documents say something different, e.g. another value, date or actor.
- not_found: the documents neither confirm nor contradict it.

Passages: every passage that supports or contradicts the claim, with its document name, page number, the passage
copied verbatim from that page and its stance. Empty only for not_found.
Use only the documents, never outside knowledge."""

VERIFY_INPUT = """{documents}

# Claims
{claims}"""
