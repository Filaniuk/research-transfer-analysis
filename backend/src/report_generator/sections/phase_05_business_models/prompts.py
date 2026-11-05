ASSET_TASK = """Read the documents of the research project "{title}" ({subtitle}) and name its core asset: the one
result of the research that carries its economic value, e.g. for RISC-V projects the open chip architecture. For a
German transfer report read by a general audience and the project leads.

- name: the core asset in 2 to 5 plain German words, e.g. 'KI-Bauwerkszwilling', never only a tool or product name.
- product: what a customer could buy: the product made from the asset and the form it comes in, at most 20 words,
  e.g. 'Online-Software, die aus Fotos eines Bauwerks ein 3D-Modell mit markierten Schäden erstellt'.
- solution: the problem it solves, said as what it saves its customers: the work, cost or risk it removes, at most 20
  words, e.g. 'Erspart manuelle Begehungen bei der Bewertung von Schäden an Bauwerken'.
- quote: words copied verbatim from the documents that show the asset.
- access: 'open' if the documents release it as open source or open data, 'protected' if they patent or keep it
  proprietary, else 'unclear'; access_quote: words copied verbatim from the documents that show it, empty if unclear.
- Plain German a 15-year-old understands; only what the documents show, never your own knowledge.

# Project steps
{steps}

# Results
{outputs}

# Documents
{documents}"""

MODELS_TASK = """How can money be made with the core asset of the research project "{title}" ({subtitle})? For a
German transfer report read by a general audience and the project leads.

Judge like an experienced business developer: start from common sense and from how companies in this asset's field
earn money today, which business models work well there and how they compare, e.g. recurring revenue from software
or licences grows without more staff, while services and work per job grow only with more people. Search results
confirm or correct this view; they never decide a score alone, and one source's figures never stand for a market.

A business model is defined by what the customer gets and who does the work, never by how the price is calculated.
Every business model earns money with the core asset itself, and says how the customer gets to it: they use it
themselves; they receive results made with it, e.g. a report or a finished part per order; they get it installed
and operated for them; they build it into their own offer under a licence; they buy data or results it produces; or
they fund it as members of a partnership. Which of these exist, and in what form, depends on the field. Consulting
or training without the asset is no business model of the asset; it may only be part of another model, e.g.
onboarding included in a complete solution.

- categories: the 6 to 10 business models companies really use in this asset's field, together covering it. Each
  clearly distinct in what the customer gets or who does the work. Pricing variants of the same offer, e.g.
  subscription, pay per use, per piece or per order, are one category. No category may be part of another, e.g.
  training that a complete solution already includes. name: 1 to 3 plain German words.
- models: the 3 or 4 categories with the strongest potential for this asset. category: its number in your list.
  meaning: what the customer gets, how they get to the core asset and who does the work, clear on its own and
  clearly different from the other options, at most 20 words, e.g. 'Kunden nutzen die Software selbst im Browser'
  or 'Das Team prüft mit dem System und liefert den Bericht'. payer: who pays, a concrete customer group, 1 to 6 words. revenue: how the money flows,
  including pricing variants, e.g. 'Jahresabo oder Preis pro Nutzung', 1 to 6 words. example_offer: an example of a
  concrete offer sold under this model, at most 12 words, never a discount or free trial.
- Rate every model on six criteria, each with score 1 to 3, why and sources:
  - relevance: how well this model matches how its customers work and buy today;
  - scalability: how far revenue can grow without costs and staff growing as fast, 3 software or licences sold many
    times, 1 work that needs people for every job;
  - fit: how well it fits the core asset, its access and what the project team can do;
  - feasibility: how little must be built, integrated and run technically for this model, 3 little, e.g. a report
    per job, 1 a lot, e.g. an online platform with hosting, updates and support; why names what must be built;
  - entry: how fast the first paying customers can be won, e.g. sales cycles, tenders, certifications or contracts
    they need, 3 within months, 1 years;
  - competition: how much room the market leaves, 3 few offers, 1 crowded; its sources are the companies that
    already offer the same or nearly the same, never this project or its partners.
  why: the main reason for the score, concrete for this option and its customers, at most 20 words, e.g. how they
  buy, what they pay today, what offers exist, what a platform costs to run. sources: 1 to 3 search results that
  confirm the reason, name and url exactly as found; none if the reason is common business sense no result shows.
- Search to confirm or correct your reasons, e.g. official bodies, studies, price lists or company pages; a reason
  needs no source to count.
- verdict: when this model is the right first choice, or why not, one sentence of at most 25 words, consistent with
  its scores.
- Fit the asset's access: an open asset earns through what is built around it, e.g. services, support, tested
  versions or memberships; a protected one through selling or licensing it.
- Plain German a 15-year-old understands: describe what something does instead of naming it, no abbreviations, no
  English terms, no jargon. Where a technical term cannot be avoided, use it and add it to the glossary with a plain
  explanation of at most 12 words; at most 3 terms.

# Core asset
{asset}

# Project
Problem: {problem}
Approach: {approach}
Goal: {goal}
Who benefits: {beneficiaries}"""
