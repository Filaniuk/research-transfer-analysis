MARKET_TASK = """Who already offers what the core asset of the research project "{title}" ({subtitle}) offers? For
a German transfer report read by a general audience and the project leads.

Search broadly for every kind of competitor, whatever its business model: companies, start-ups, service providers,
open-source projects and research spin-offs that offer the same or nearly the same to the same customers, in Europe,
the USA and elsewhere. The business models below are only names to reuse; never limit the search to them.

Report only facts the search results state. Never judge, rate or compare the competitors; the readers decide.

- features: always list them first: the 6 to 8 capabilities that create value for customers in this field and set
  offers apart, so that some established offers have each one and others do not. About half with kind 'asset': what
  the core asset does. The others with kind 'market': what established offers in this field provide beyond the core
  asset and customers pay for. Each one professional and specific to this field; never a general software function
  every product has, e.g. user accounts, team collaboration, data export or a login. No two may overlap and none may
  be part of another; merge them instead. Name each one the way companies in this field name it on their own pages,
  never narrower. name: 1 or 2 plain German words, at most 18 letters; what it does, never how it works. meaning:
  always fill it, a feature without it is invalid: one plain German sentence of at most 20 words that says what
  counts as having it, so a company's own pages can show it or not.
- competitors: always fill it, an answer without competitors is invalid: the 6 to 10 most important competitors
  the search results show, never this project or its partners: first those that offer
  the core asset's main capability to the same customers, ordered by how closely they do; tools from neighbouring
  fields only if there are fewer than 6 of those. name: its usual short name, at most 4 words. url: its own page,
  exactly as found. business_model: how it earns money, 1 to 3 plain German words; a name from the list below only
  where it really fits. country: the ISO 3166-1 alpha-2 code of the country of its head office, e.g. 'DE' or 'US'.
- Plain German a 15-year-old understands: describe what something does instead of naming it, no abbreviations, no
  English terms, no jargon. Where a technical term cannot be avoided, use it and add it to the glossary with a plain
  explanation of at most 12 words; at most 3 terms.

# Core asset
{asset}

# Business models in this field
{models}

# Project and partners, never competitors
{own}"""

CHECKS = """- checks: for each feature below the {material} show that {name} itself offers, judged by its meaning and
  also under another name, one or two entries: feature, its number below; quote: the one sentence or phrase that
  states best what its own product or service does, at most 30 words, copied verbatim, character for character. A
  slogan or general promise does not count, nor what a customer or partner did or built, nor another company's
  product, e.g. in a comparison or list of tools, nor a general article. Leave out every feature they do not show;
  never guess."""

PROFILE_TASK = """Research the company "{name}" ({url}) for a German transfer report read by a general audience. Every
search names "{name}": its company facts and what it offers, e.g. its about and product pages.

Report only facts the search results state, never your own knowledge; never judge or rate it.

- country: the ISO 3166-1 alpha-2 code of the country of its head office, e.g. 'DE'. headquarters: city and country
  of that head office in German, e.g. 'Wien, Österreich'. founded: the year it was founded, 0 if no result states it.
- offer: always fill it: what it offers, for what and for whom, in one sentence, at most 22 words. Start with a verb,
  e.g. 'Entwickelt', 'Bietet' or 'Vertreibt', and say each thing once. customers: always fill it: who buys it, at
  most 8 words.
- Plain German a 15-year-old understands, no abbreviations, no English terms except names."""

EVIDENCE_TASK = """Which of the features below does "{name}" offer, as the texts below from its own website show it?
For a German transfer report.

{checks}

# Features
{features}

# Texts from the website of {name}
{texts}"""

PLAN_TASK = """Plan the next reading of the website of "{name}", to find out whether it offers each feature below.
Think about which of its pages would name each feature: product, solution, feature, service, use-case, pricing,
documentation or help pages, rather than news, jobs, legal or blog pages.

- urls: at most {pages} pages to read next, best first, copied exactly from the pages not read yet; fewer or none
  if no other page there could show a feature.
- queries: at most {queries} searches of its site, each for one feature that no page in the list seems to cover:
  2 to 5 words a page of this company would use for it, in the language of the site.

# Features still to find
{features}

# Pages already read
{read}

# Pages not read yet
{unread}"""

JUDGE_TASK = """Check each claim below about {name} strictly, from its quote and the text around it, never from your
own knowledge. Each claim names a feature, what exactly counts as having it, the source, how that page begins, the
passage around the quote, and the quote.

- verdicts: one per claim: claim, its number below, and verdict:
  - 'offered' only if the quote states what the own product or service of {name} does, and this meets the
    feature's description, also under another name;
  - 'unclear' in every other case: a slogan, a general promise or an opinion; a different capability; what a
    customer or partner did or built; another company's product, e.g. on a page that compares or lists tools; a
    definition or general explanation of a term or technology; a general article; a plan for the future.

# Claims
{claims}"""

STANDING_TASK = """Which of the features below does the research project "{title}" ({subtitle}) offer, as its
documents show it? Only what the documents show, never your own knowledge.

{checks}

# Features
{features}

# Documents
{documents}"""
