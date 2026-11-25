ASSET_TASK = """Read the documents of the research project "{title}" ({subtitle}) and name its core asset: the one
result of the research that carries its economic value, e.g. for RISC-V projects the open chip architecture. For a
German transfer report read by a general audience and the project leads.

- name: the core asset in 2 to 5 plain German words, e.g. 'Offene Chiparchitektur', never only a tool or product name.
- product: what the asset could become for a customer and what it does for them, at most 20 words, e.g.
  'Chipdesign, das Hersteller in ihre eigenen Prozessoren einbauen'; never how it is sold, e.g. as a licence or
  subscription, and never a finished product the documents do not show.
- solution: the problem it solves, said as what it saves its customers: the work, cost or risk it removes, at most 20
  words, e.g. 'Erspart Herstellern Lizenzgebühren und die Entwicklung eines eigenen Prozessors'.
- quote: one passage that names or describes the asset itself, copied character by character from the documents
  below, no word added, changed or left out; never from the project name above, the project steps or the results,
  which are summaries.
- access: 'open' if the documents release it as open source or open data, 'protected' if they patent or keep it
  proprietary, else 'unclear'; access_quote: a passage copied the same way that shows it, empty if unclear.
- Plain German a 15-year-old understands; only what the documents show, never your own knowledge.

# Project steps
{steps}

# Results
{outputs}

# Documents
{documents}"""

ASSET_AGAIN = """The quote "{quote}" is not in the documents. Answer again with a quote copied character by character
from the documents, no word added, changed or left out."""

MODELS_TASK = """How can money be made with the core asset of the research project "{title}" ({subtitle})? For a
German transfer report read by a general audience and the project leads.

Judge like an experienced business developer: start from common sense and from how companies in this asset's field
earn money today, which business models work well there and how they compare, e.g. recurring revenue from software
or licences grows without more staff, while services and work per job grow only with more people. Search results
confirm or correct this view; they never decide a score alone, and one source's figures never stand for a market.

Judge realistically, neither optimistically nor cautiously. Fit and entry start from what exists today, as the
project status shows, e.g. a research prototype of a university team, and from what this team would still need for
each model, e.g. a finished and supported product, staff for every job, certified experts, liability or a company
that sells it. Relevance, scalability and feasibility follow from how the model works and how this field buys, as
common sense and the search show; the team's status does not lower them. Compare the four models with each other on
every criterion: where one is clearly better, its score is higher; equal scores only where they truly do not differ.
Use the whole scale from 1 to 5. A 5 needs a search result that states the reason. No model wins customers within
months unless a source shows that customers buy such an offer this way today.

A business model is defined by what the customer gets and who does the work, never by how the price is calculated.
Every business model earns money with the core asset itself and says how the customer gets to it. Derive the
business models from this research and its field: search how companies that sell comparable results to the same
customers earn money today, and name the models they use, in the words of this field. Pricing variants of the same
offer, e.g. buying a licence, a subscription, platform access, pay per use, per piece or per order, are one business
model. A licence is a business model of its own only when other companies build the asset into their own products.
Consulting or training without the asset is no business model of the asset; it may only be part of another model,
e.g. onboarding included in a complete solution. Wrong, because these are one model or no model of the asset:
- 'Software im Abo' and 'Software-Lizenzverkauf' as two models: the customer gets the same software either way;
- 'Simulationssoftware im Abo' and 'Simulationssoftware als Lizenz' as two models: only the price differs;
- 'Gutachten pro Auftrag' and 'Gutachten im Rahmenvertrag' as two models: the same report, priced differently;
- 'Schulung und Einweisung' as a model: training without the asset.

- categories: the 6 to 10 business models that fit this asset and its field best, together covering how it can earn
  money. The first is always software customers use themselves, e.g. an app or an online platform, often with
  artificial intelligence built on the asset; today a main way to earn money with research results. Each clearly
  distinct in what the customer gets or who does the work; no category may be part of another, e.g. training that a
  complete solution already includes. name: 1 to 3 plain German words, named for this field, e.g. 'Prüfsoftware im
  Abo'.
- models: exactly 4 different categories with the strongest potential for this asset, always including the first,
  software, rated as fairly as the others. category: its number in your list.
  meaning: what the customer gets, how they get to the core asset and who does the work, clear on its own and
  clearly different from the other options, at most 20 words, e.g. 'Kunden nutzen die Software selbst im Browser'
  or 'Das Team prüft mit dem System und liefert den Bericht'. payer: who pays, a concrete customer group, 1 to 6
  words. revenue: how the money flows, including pricing variants, e.g. 'Jahresabo oder Preis pro Nutzung', 1 to 6
  words. example_offer: an example of a concrete offer sold under this model, at most 12 words, never a discount or
  free trial.
- Rate every model on five criteria, each with score 1 to 5, why and sources:
  - relevance: how well this model matches how its customers work and buy today, 5 they routinely buy such offers
    this way, 1 they hardly buy it this way;
  - scalability: how far revenue can grow without costs and staff growing as fast, 5 software sold many times, 3 a
    product or licence that needs some work per customer, 1 work that needs people for every job, e.g. a report or
    a project per building;
  - fit: how well it fits the core asset, its access and what the project team can do, 5 the team could offer it
    with what it has, 1 it needs skills or a company the team lacks;
  - feasibility: how little must be built, integrated and run technically for this model, 5 little, e.g. a report
    per job, 1 a lot, e.g. an online platform with hosting, updates and support; why names what must be built;
  - entry: how fast the first paying customers can be won, e.g. sales cycles, tenders, certifications or contracts
    they need, 5 within months, 3 about a year, 1 several years.
  why: the main reason for the score, concrete for this option and its customers, at most 20 words, e.g. how they
  buy, what they pay today, what offers exist, what a platform costs to run. sources: 1 to 3 search results whose
  text states this very fact for the same customers and field, name and url exactly as found. A page about another
  industry or other customers, a general definition or lexicon entry, or a page about the project itself is no
  source; none if no result states the fact.
- Search to confirm or correct your reasons: how these payers buy such offers today, e.g. tenders, framework
  contracts or price lists, and which companies already sell such an offer in this field. Search for the field and
  its customers, never for the project itself; a reason needs no source to count.
- Never recommend a model or rank them; the readers decide.
- Fit the asset's access: an open asset earns through what is built around it; a protected one through selling or
  licensing it.
- Plain German a 15-year-old understands: describe what something does instead of naming it, no abbreviations, no
  English terms, no jargon. Where a technical term cannot be avoided, use it and add it to the glossary with a plain
  explanation of at most 12 words; at most 3 terms.

# Core asset
{asset}

# Project
Problem: {problem}
Approach: {approach}
Goal: {goal}
Status: {status}
Team: {team}
Who benefits: {beneficiaries}"""

SOURCES_TASK = """Reasons for the scores of business models of the research project "{title}", each with one search
result cited for it, and the texts of these results. For each reason and source, judge from that result alone whether
it states the reason's fact for the same customers and field.

- items: one per reason and source; key: its key, e.g. 'S1'; quote: one passage of the result that states the fact,
  copied character for character in the result's language, never translated, without quotation marks or '…'.
- quote stays empty if the result does not state the fact, is about another industry or other customers, only
  defines terms in general or is about the project itself. When in doubt, empty.

# Reasons
{reasons}

# Results
{results}"""
