RIVAL_RULES = """Its competing offer is one of its main offers and does the main job of the core asset, or the job of
  one of its parts, on the same kind of object. A name in a list of alternatives, competitors or companies, e.g. on a
  company database, is only a lead: keep it only if a result shows its own offer. Never: the project, its institutions
  or anything the institutes taking part run, e.g. a chair, lab or research group; a tool or platform the project
  builds on, listed below; a service provider or company that would use the core asset rather than offer it; a large
  company whose similar offer the results do not show; a general agency, consultancy or platform for many industries; an association, society or
  network; a private person's or student's project, e.g. a code repository under a personal account that nothing shows
  others use; an offer still under construction; an offer for
  other objects, e.g. machines or aircraft instead of buildings; an offer that only serves the same objects or
  customers in another way, e.g. their operation, energy, facility or workplace management. name: the name that tells
  the company apart from others with a similar name, e.g. 'Bachmann electronic' rather than 'Bachmann', or its
  competing offer, at most 4 words. url: its home page or the page of its competing offer, exactly as found; never a
  news, blog or article page. country: the ISO 3166-1 alpha-2 code of the country of its head office, e.g. 'DE' or
  'US'."""

MARKET_TASK = (
    """Who already offers what the core asset of the research project "{title}" ({subtitle}) offers? For
a German transfer report read by a general audience and the project leads.

Search broadly for every kind of competitor, whatever its business model: companies, start-ups, service providers,
open-source projects and research spin-offs that offer the same kind of thing as the core asset to the same
customers, in Europe, the USA and elsewhere. Search for offers, not for market reports: the words a buyer would type
to find such a product, in German and in English; 'alternatives to' a competitor found; lists and comparisons of such
products.

Report only facts the search results state. Never judge, rate or compare the competitors; the readers decide.

- features: always list them first: exactly {core} capabilities of the core asset that create value for customers in
  this field, so that some offers have each one and others do not: what the project steps below show the project
  does. The first one is its main job: what a customer buys the core asset for, e.g. finding the damage, named as
  broadly as the competitors' offers do it: never the project's special case, stage or target group, e.g.
  'Prüft Bauwerke auf Schäden', not 'Prüft Spannbetonbrücken vor der Abnahme auf Risse'. The second one is what
  is new about the project, as 'What is new' below states it, named as a capability a buyer understands, e.g.
  'Verbindet Bilddaten mit dem Bauwerksmodell'; keep it even if no competitor offers it, since the table must show
  what sets the project apart; skip this rule if nothing new is stated below. Unlike the others it keeps exactly what
  is new: its meaning names which part feeds what into which, at which scale or level, and its test asks a page to
  state that same link; any other combination of models, data or modules does not count, e.g. 'States that damage
  found in single images is carried into a model of the whole structure; linking modules or data sources in general
  does not count'. The others follow by how much they set it apart, e.g. what it adds that others lack. Each one a
  professional capability of this very field that a company's own product pages can state; never a general
  software or organizational function, e.g. user accounts, team access, collaboration, support, data export or
  links to other programs, nor what others grant, e.g. an approval by authorities. Working with a data standard of this field counts, e.g. building
  models (BIM), as does following a standard of this field, e.g. a rating to a norm. No two may overlap, nor differ
  only in how the same result is shown, stored or documented; merge them instead. Name each one the way companies in
  this field name it on their own pages, never narrowed to the project's own focus, e.g. the special kind of object,
  person or data it studies: 'Findet Schäden am Bauwerk', not 'Findet Risse an Spannbetonbrücken'; each one but
  what is new a capability that competitors you list can state too. name: 1 or 2 plain German words, written as
  German writes them, e.g. 'Schadenserkennung'; what it does, never how it works, and never more than its meaning
  says, e.g. 'Echtzeit' only if the test asks for live data. meaning: always fill it, a feature
  without it is invalid: what counts as having it at all, at most 10 plain German words (for what is new at most 14),
  one capability, never two joined by 'and', naming the object it works on, without details of where, on which part
  or with which device unless the capability is exactly that, nor when or for whom it is done, e.g. 'vor
  der Serienreife'; e.g. 'Findet Schäden am Bauwerk selbst auf Bildern'. test: always fill it: the yes-or-no test a
  checker applies to a page, what the page must state about the offer itself for a tick and what does not count, at
  most 25 English words, as broad as the meaning and never asking for the project's own data, scale or special case
  except for what is new; it asks for one thing only and for the result, never for a technique or for two things at
  once, e.g. 'States that it simulates how smoke spreads in rooms, by whatever method', not 'using fluid dynamics
  and AI'; e.g. 'States that it finds damage in images automatically; inspections done by staff or a
  general mention of AI do not count'. Never a feature nearly every offer in this field claims, e.g. high performance,
  energy efficiency or AI, unless its test asks for something specific; no two features may rest on the same thing,
  e.g. two that both follow from using one open standard.
- competitors: always fill it, an answer without competitors is invalid: the 8 to 12 competitors the search results
  show that offer the same kind of thing as the core asset to the same customers, ordered by how closely they do.
  Search for offers that do what the whole project does, combining its parts as described below; those covering more
  of the whole come first. The project's own documents compare it with these offers: {named}. Search each one first
  and list it when a result shows its own competing offer.
  """
    + RIVAL_RULES
    + """
- Plain German a 15-year-old understands: describe what something does instead of naming it, no abbreviations, no
  English terms, no jargon. Where a technical term cannot be avoided, use it and add it to the glossary with a plain
  explanation of at most 12 words; at most 3 terms.

# Core asset
{asset}

# How the project works as a whole
{concept}

# Project steps
{steps}

# The project, its partners and the tools it builds on, never competitors
{own}"""
)

COMPANIES = """companies, start-ups, service providers and spin-offs that sell such an offer, in Europe, the USA and
elsewhere: search the words a buyer would type, in German and in English, vendor lists and product comparisons"""
TOOLS = """open-source tools, research software and models that others can use, with a website, documentation or code
page of their own: search in English for the best-known ones of this field, by the words their makers use, and for
reviews and lists that compare such tools"""
PARTS = """offers that do the job of one of the project's parts or combine several of them, as described below: search
for each part on its own, by what it does, in the words of its field"""
EUROPE = """offers from Europe: companies, university spin-offs, institutes and research software from Germany,
Austria, Switzerland and the rest of Europe: search in German and in English, each time with 'Europe' or the name of
one of its countries in the query"""
FOCUSES = (COMPANIES, TOOLS, PARTS, EUROPE)
ALTERNATIVES = """alternatives to the offers found already, listed below: search for 'alternatives to', 'vs' and
'compared with' for each of the closest ones, and for studies and lists that name several of them"""

SCOUT_TASK = (
    """Who already offers what the core asset of the research project "{title}" ({subtitle}) offers? For a German
transfer report read by a general audience and the project leads. This search looks only for {focus}. Other searches
find the rest.

Use what you know about this field to choose what to search for, but list only offers the search results show.

- competitors: up to 12, the closest first, as many as the results show; an empty list if they show none.
  """
    + RIVAL_RULES
    + """

# Core asset
{asset}

# How the project works as a whole
{concept}

# Found already, never list them again
{found}

# The project, its partners and the tools it builds on, never competitors
{own}"""
)

SCOUT_AGAIN = """{task}

# Search results
{results}

You answered with an empty list. Go through the results one by one and list every offer they name that does this job or
a part of it, also research software; an empty list only if no result names one."""

RIVALS_TASK = """Which companies, products or offers do the documents of a research project below compare the
project with, e.g. in a market overview, a comparison table or the state of practice? names: each one as written in
the documents, e.g. 'PlanRadar'; never the project itself, its partners, funders or the tools it uses; none if the
documents compare it with none.

# Documents
{documents}"""

CHECKS = """- checks: one answer per question below, in its order, each judged on its own against all the {material}:
  feature, the number of the question; offered: whether the {material} show that {name} itself has that capability
  with this offer: {offer}; quote: if offered, the one sentence or phrase that shows it best, at most 30 words, copied
  verbatim, character for character, else empty; translation: if the quote is neither German nor English, its English
  translation, else empty. Judge by the meaning of the feature, also when the {material} state it in other words, as
  part of a broader capability or for a similar object or data; the test says what to look for and what does not
  count. Say no to a slogan or general promise, to people doing by hand or as a service what the feature says the
  offer does by itself, to a goal, plan or future work not done yet, to the capability for a wholly different kind of
  object, e.g. machines instead of buildings, to another product or service of {name}, to what a customer or partner
  did instead of the offer, to another company's product, e.g. in a comparison or list of tools, and to a general
  statement about a technology, standard or market. Read on its own, the quote must say that the offer does what the
  question asks: say no where it only names the same subject or says the opposite, e.g. that smoke stays where it is
  does not show that its movement is computed, or speaks of synthetic data where real data is asked. No quote, no yes; never guess."""

PROFILE_TASK = """Research the company "{name}" ({url}) for a German transfer report read by a general audience. Every
search names "{name}", never only 'site:' and an address: its company facts and what it offers, e.g. its about and
product pages.

Report only facts the search results state about the company behind {url}, never about another company with a
similar name, and never your own knowledge; never judge or rate it. If no result states a field, leave a text field
empty and set a number to 0; never write '0', 'unbekannt' or 'keine Angabe' into a text field.

- site: the home page of its own website, exactly as found; never a news site, shop, directory or reseller, also when
  {url} is one.
- country: the ISO 3166-1 alpha-2 code of the country of its head office, for a tool of the institute that develops
  it, e.g. 'DE'; country_quote: the passage of a result that shows this country, e.g. the address, the city or the
  university, copied character by character; both empty if no result shows it, never a guess. headquarters: city and
  country of that head office in German, e.g. 'Wien, Österreich'. founded: the year it was founded, for a tool or model
  the year it was first released or its development began, never the year its maker was founded; founded_quote: the
  passage of a result that says so and holds that year, copied character by character. Never a year that belongs to
  something else, e.g. a data set or a paper, as in 'epiworld (Vega Yon 2026)'.
- business_model: how it earns money with that offer, 1 to 3 plain German words, e.g. 'Software-Abo', 'Lizenz',
  'Auftragsarbeit' or 'kostenlos, quelloffen'.
- offer: always fill it: its offer that comes closest to the core asset below, never the whole company: what it
  offers, for what and for whom, in one sentence, at most 22 words. Start with a verb, e.g. 'Entwickelt', 'Bietet'
  or 'Vertreibt', and say each thing once. customers: always fill it: who buys that offer, at most 8 words.
- closed: if a result says it is insolvent, closed, liquidated or no longer sells that offer, the passage that says
  so, copied character by character from the result, also from its title; else empty. Search for this too.
- maker: the number of the institute or person below that develops or runs that offer, 0 if none of them does;
  another institute of the same university or a mere user, partner or funder does not count. maker_quote: the
  passage of a result that says so, copied character by character; else empty.
- Plain German a 15-year-old understands, no abbreviations, no English terms except names.

# Core asset
{asset}

# Institutes and people of the research project
{makers}"""

CAPABILITIES_TASK = """What can the offer of "{name}" do, as the texts below from its own website state it? For a
German transfer report that compares the offers in this field. The offer: {offer}

- capabilities: every professional capability of this offer the texts state, each once, at most 30, in 1 to 4
  plain German words, e.g. 'Wärmebild-Auswertung' or 'Prüf-App fürs Handy': what it does for its users in this field, also how it
  captures data, e.g. by drone, and the standards of this field it works with, e.g. building models (BIM) or a rating
  to a norm. Never a general software or organizational function, e.g. user accounts, team access, support, data
  export or links to other programs; never another product of {name}, a slogan or a promise; never guess.

# Texts from the website of {name}
{texts}"""

FEATURES_TASK = """Which capabilities set the offers in the field of the core asset below apart? For a German transfer
report that compares the research project "{title}" with its competitors in a table, one capability per row. Below
are the core features of the project and, per competitor, the capabilities its own website states.

- features: {count} capabilities beyond the core features, or fewer if the lists hold no more, each named in the
  lists of at least two competitors, those most competitors offer first. Merge capabilities that mean the same,
  also under other names;
  none may overlap with another one or with a core feature: before you list one, check it against each core feature,
  and leave it out if it is that capability under another name or a part or kind of it. Two overlap when one
  sentence of a website could prove both, e.g. simulating a measure, comparing scenarios of measures and rating the
  effect of measures are one capability; keep the one most competitors offer. Each a broad capability buyers compare offers by, never
  a detail of one sensor, effect or signal, e.g. 'Sensorsimulation' rather than 'Radar-Mehrwegeausbreitung' or
  'Linsenverschmutzung'. Never a general software or organizational function,
  e.g. user accounts, team access, support, data export or links to other programs; working with a data standard of
  this field or following one counts, e.g. building models (BIM) or a rating to a norm. name: 1 or 2 plain German
  words, written as German writes them, e.g. 'Wärmebildanalyse', never English or a foreign word most people do not
  know, also where the lists use one, and never more than its meaning says, e.g. 'Echtzeitdaten' only if the test
  asks for live data, else 'Echte Daten'. meaning:
  what counts as having it at all, at most 10 plain German words, one capability, never two joined by 'and', naming
  the object it works on, without details of where, on which part, with which device or to which end unless the
  capability is exactly that, e.g. 'Wertet Wärmebilder eines Bauwerks aus'. test: the yes-or-no test a checker
  applies to a page, what the page must state about the offer itself for a tick and what does not count, at most 25
  English words. Never a capability nearly every offer in this field claims, e.g. high performance, energy efficiency
  or AI, unless its test asks for something specific; none may rest on the same thing as another one or a core
  feature, e.g. two that both follow from using one open standard. offered_by: the numbers of the competitors whose
  list names it; only where it means the same capability for the same kind of object.
- core: the core features below again, in their order and with their names, each meaning and test worded as broadly
  as the competitors' lists name that capability, so that a competitor doing the same job counts; never the
  project's own data, object, scale or target group, e.g. 'Findet Schäden am Bauwerk', not 'Findet Risse an
  Spannbetonbrücken'; its test asks for one thing only and for the result, never for a technique or for two
  things at once. Keep the second one exactly as it is, it states what is new.
- Plain German a 15-year-old understands, no abbreviations, no English terms.

# Core asset
{asset}

# Core features
{core}

# Competitors and the capabilities their websites state
{lists}"""

OVERLAP_TASK = """Below are the rows of a table that compares the offers in one field. Which rows repeat an earlier one? A row
repeats an earlier one when it is a part, a kind, a use or another wording of the same capability, so that a reader
would ask why both are listed, or when an offer that has one of them nearly always has the other, e.g. 'Findet Risse'
and 'Erkennt Schäden', or 'Plant Drohnenflüge' and 'Steuert Drohnen'.

- repeats: the numbers from {first} on that repeat an earlier row, however it is worded; empty if every row is about
  something else.

# Rows
{rows}"""

DESCRIBE_TASK = """What is "{name}", as the texts below from its own website or publication present it? For a German transfer
report read by a general audience.

- offer: what it offers, for what and for whom, in one sentence, at most 22 words, starting with a verb, e.g. 'Bietet',
  'Entwickelt' or 'Vertreibt'. The passages below show which of its offers is meant. Say what sets it apart from
  similar offers rather than what all of them do. A tool for many fields is described as one, e.g. 'Vertreibt eine
  Simulationssoftware für viele Branchen, etwa Verkehr und Medizin', never as if made for one example of its use.
- customers: who uses or buys it, at most 8 words; empty if the texts do not say.
- business_model: how it earns money with it, 1 to 3 words, e.g. 'Software-Abo', 'Lizenz' or 'Auftragsarbeit';
  'kostenlos, quelloffen' if the texts show a free licence such as MIT, Apache or GPL; empty if the texts do not say.
- unfinished: if the texts say that this very offer cannot be used or ordered yet, e.g. 'under construction', 'coming
  soon', 'im Aufbau' or only planned, the passage that says so, copied character by character in its own language, also
  from a title or menu; else empty. A new version or single function still to come does not count.
- Only what the texts state, never your own knowledge. Plain German a 15-year-old understands, no abbreviations, no
  English terms except names.

# Passages on the offer
{passages}

# Texts
{texts}"""

EVIDENCE_TASK = """Which of the features below does "{name}" offer, as the texts below from its own website show it?
For a German transfer report.

{checks}

# Questions
{features}

# Texts from the website of {name}
{texts}"""

QUOTES_AGAIN = """You said yes to the questions {numbers}, but gave no quote, one that is not in the material above or the
quote of another question. Answer these questions again, by their numbers: quote the one sentence or phrase that shows
this capability, a different one for each, copied character by character from the material above, no word added,
changed, joined or left out. If nothing there shows it, offered is false."""

PLAN_TASK = """Plan the reading of the website of "{name}", to find out whether it offers each feature below.
Think about which of its pages would name each feature: product, solution, feature, service, use-case, pricing,
documentation or help pages, rather than news, jobs, legal or blog pages.

- urls: at most {pages} pages to read, best first, copied exactly from the pages below; fewer or none if no page
  there could show a feature.

# Features
{features}

# Pages
{listed}"""

PROJECT_PAGES_TASK = """Which of the features below does the research project "{title}" ({subtitle}) offer, as its own
web pages and its partners' pages about it show? Search for the project's own website, e.g. its pages on its
technology, components and results, and read them in full. Only what pages about this very project state, never
your own knowledge and never another project with a similar name.

{checks}

# Still open in the project, by its own sources: no quote shows that it does this already
{open}

# Questions
{features}"""

STANDING_TASK = """Which of the features below does the research project "{title}" ({subtitle}) offer, as its
documents show it? Only what the documents show, never your own knowledge.

{checks}

# Still open in the project, by its own sources: no quote shows that it does this already
{open}

# Questions
{features}

# Documents
{documents}"""
