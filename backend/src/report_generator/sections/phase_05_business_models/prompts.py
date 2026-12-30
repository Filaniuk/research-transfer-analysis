ASSET_TASK = """Read the documents of the research project "{title}" ({subtitle}) and name its core asset: the one
result of the research that carries its economic value, e.g. for RISC-V projects the open chip architecture. For a
German transfer report read by a general audience and the project leads.

The core asset is a result of the whole project as the concept below describes it, and it holds what is new about
the project: never only one of its parts or one partner's share, e.g. not one of several coupled models when the
coupling is what is new, unless the concept shows that this part alone carries the value.

- name: the core asset in 2 to 5 plain German words, e.g. 'Offene Chiparchitektur', never only a tool or product name.
- product: what the asset could become for a customer and what it does for them, at most 20 words, e.g.
  'Chipdesign, das Hersteller in ihre eigenen Prozessoren einbauen'; it names what is new about the project, as the
  concept below states it, so it fits no other offer; never how it is sold, e.g. as a licence or subscription, and
  never a finished product the documents do not show.
- solution: the problem it solves, said as what it saves its customers: the work, cost or risk it removes, at most 20
  words, e.g. 'Erspart Herstellern Lizenzgebühren und die Entwicklung eines eigenen Prozessors'.
- quote: one passage that names or describes the asset itself, copied character by character from the documents
  below, no word added, changed or left out; never from the project name above, the project steps or the results,
  which are summaries.
- access: 'open' if the documents release it as open source or open data, 'protected' if they patent or keep it
  proprietary, else 'unclear'; access_quote: a passage copied the same way that shows it, empty if unclear.
- Plain German a 15-year-old understands; only what the documents show, never your own knowledge.

# How the project works as a whole
{concept}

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

Judge realistically, neither optimistically nor cautiously. Each criterion judges one thing only, never another
criterion's: what must still be built or run (e.g. a finished, supported product or a platform) counts only for
feasibility; what the team would still need to sell (a company, sales staff, certified experts, liability) only for
entry, which starts from what exists today, as the project status shows, e.g. a research prototype of a university
team. Relevance, scalability and fit follow from how the model works, how this field buys and what the asset is; the
team's status does not lower them. Before scoring, rank the four models against each other on every criterion, then
score along that ranking: the model clearly best on a criterion gets the highest score, a clearly weaker one a lower
score; equal scores only where two models truly do not differ, never the same score for all four. Use the whole
scale from 1 to 5. No model wins customers within months unless a source shows that customers buy such an offer this
way today.

A business model is defined by what the customer gets and who does the work, never by how the price is calculated.
Every business model earns money with the core asset itself and says how the customer gets to it. Derive the
business models from this research and its field: search how companies that sell comparable results to the same
customers earn money today, and name the models they use, in the words of this field. Pricing variants of the same
offer, e.g. buying a licence, a subscription, platform access, pay per use, per piece or per order, are one business
model. A licence is a business model of its own only when other companies build the asset into their own products.
Consulting or training without the asset is no business model of the asset; it may only be part of another model,
e.g. onboarding included in a complete solution. Wrong, because these are one model or no model of the asset:
- 'Software im Abo' and 'Software-Lizenzverkauf' as two models: the customer gets the same software either way;
- 'Prüfsoftware im Abo' and 'Bestandsplattform' as two models: both are software the customer uses itself, in the
  browser or on a platform, for a few buildings or a whole portfolio; one option, whichever the customers;
- 'Simulationssoftware im Abo' and 'Simulationssoftware als Lizenz' as two models: only the price differs;
- 'Gutachten pro Auftrag' and 'Gutachten im Rahmenvertrag' as two models: the same report, priced differently;
- 'Schulung und Einweisung' as a model: training without the asset.

- categories: the 6 to 10 business models that fit this asset and its field best, together covering how it can earn
  money, the best fitting first. Decide yourself which ones fit. Ideas to weigh, none of them required: software
  customers use themselves, sold as a licence or subscription; the product as a service, where the team runs it and
  customers pay for the result; services such as studies, inspections or adaptations done with the asset; a licence
  for manufacturers who build it into their own products; selling data, a device or a component; running it together
  with a partner. Leave out what does not suit the asset and add what this field uses instead. Each clearly
  distinct in what the customer gets or who does the work; no category may be part of another, e.g. training that a
  complete solution already includes. At most one category is software the customer uses itself. name: a label of 1
  to 3 plain German words that names the offer, named for this field, e.g. 'Prüfsoftware im Abo', never a sentence
  such as 'Kunden nutzen Software'.
- models: exactly 4 different categories with the strongest potential for this asset, whichever they are, none
  preferred because of its kind. category: its number in your list.
  meaning: what the customer gets, how they get to the core asset and who does the work, clear on its own and
  clearly different from the other options, at most 20 words, e.g. 'Kunden nutzen die Software selbst im Browser'
  or 'Das Team prüft mit dem System und liefert den Bericht'. payer: who pays, a concrete customer group, 1 to 6
  words. revenue: how the money flows, including pricing variants, e.g. 'Jahresabo oder Preis pro Nutzung', 1 to 6
  words. example_offer: an example of a concrete offer sold under this model, at most 12 words, never a discount or
  free trial.
- Rate every model on five criteria, each with score 1 to 5 and why:
  - relevance: how well this model matches how its payers work and buy today, compared with the other three models,
    5 they routinely buy such offers this way and it is the usual way in this field, 3 some buy this way, 1 they
    hardly buy it this way; 3 at most where the reason says they rarely do; e.g. operators may routinely commission inspection reports but rarely license data;
  - scalability: how far revenue can grow without costs and staff growing as fast, 5 software sold many times, 3 a
    product or licence that needs some work per customer, 1 work that needs people for every job, e.g. a report or
    a project per building;
  - fit: how well the model suits the kind of core asset, its access and the team's skills: a digital asset such as
    software, an AI model, a knowledge graph or data suits software, licences and data offers; an asset that needs
    expert work on site suits services; 5 the model sells the asset in its own form and uses the team's core skills,
    1 the asset must become something else or the model needs a core skill the team lacks; never lowered because a
    product is not finished yet (feasibility) or a company or sales are missing (entry);
  - feasibility: how little must be built, integrated and run technically for this model, 5 little, e.g. a report
    per job, 1 a lot, e.g. an online platform with hosting, updates and support; why names what must be built;
  - entry: how fast the first paying customers can be won, e.g. sales cycles, tenders, certifications or contracts
    they need, 5 within months, 3 about a year, 1 several years; 3 at most where the payers must run a public
    tender, as authorities and public hospitals often do; why names the usual time, e.g. 'etwa ein Jahr'.
  why: the main reason for this option's own score, about this option and its customers only, at most 20 words, e.g.
  how they buy it, what they pay today, what offers exist, what a platform costs to run; never a comparison of the
  options and never the same sentence for two options.
- Search to confirm or correct your reasons: how these payers buy such offers today, e.g. tenders, framework
  contracts or price lists, and which companies already sell such an offer in this field. Search for the field and
  its customers, never for the project itself.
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
How it works as a whole: {concept}
Status: {status}
Team: {team}
Who benefits: {beneficiaries}"""

EVIDENCE_TASK = """Find the facts behind the scores of one business model of the research project "{title}", for a
German transfer report read by a general audience and the project leads. Core asset: {asset}

Option: {name}. {meaning} Payer: {payer}. Money flow: {revenue}.
Scores from 1 (weak) to 5 (strong) and their main reasons:
{scores}

- For each criterion 2 or 3 bullets, each a fact a source states that explains why the score is as high or as low as
  it is:
  - relevance: how these payers buy such offers today, how common this way of buying is in their field;
  - scalability: what each further customer costs in work, staff or operation for such offers;
  - fit: what the core asset is and what the team has shown it can do, from the project documents, and which kind
    of offer suits such an asset;
  - feasibility: what must be built, integrated and run for such an offer;
  - entry: how long and through which steps these customers buy, e.g. tenders, pilots, certifications.
  Each bullet: text: the fact in plain German, at most 15 words, e.g. 'Bausoftware wird meist im Jahresabo
  verkauft'; quote: the passage of the source that states it, at most 40 words, copied character for character in
  the source's language, never translated, without quotation marks or '…'; source: the search result's URL exactly
  as found, or the project document's name exactly as given below.
- Only facts for the same payers and field or about this project; never a page about another industry, a general
  definition or your own knowledge. Look at whose page it is: never a maker of another kind of product, e.g. of kitchen
  equipment or cleaning services for a simulation software, even if its text uses the same words. A bullet whose quote its source does not hold is removed; fewer bullets are fine.
- Search for each criterion: how these payers buy and use such offers, prices, tenders, sales cycles and providers
  in this field.

# Project documents
{documents}"""

REVISION_TASK = """A German transfer report rates one business model for this research product: {asset}

Option: {name}. {meaning} Payer: {payer}. Money flow: {revenue}.
Below, for each criterion, are its score from 1 (weak) to 5 (strong), the reason the report gives and the numbered facts
it prints under the reason, each with the quote it rests on. The reason was written before the facts were found, so a
reader may see one contradict the other. Find these cases; there are few, most reasons stay as they are.

- unproven: the numbers of the facts whose quote is about something else or lacks the fact's main point, e.g.
  'Zertifizierungen sind erforderlich' with a quote that only asks for pilot customers, or 'Aufträge werden zeitnah
  vergeben' with one that only names the customers. A quote that says the same in other words, in another language or
  in more detail proves its fact, and so does one a reader would draw the fact from. Empty in most cases; leave a fact
  out of this list if you are unsure.
- against: the numbers of the facts that say the opposite of the reason, so that both cannot be true, e.g. 'Behörden
  müssen Aufträge oft ausschreiben' against 'Keine lange Beschaffung'. Not a fact that adds to the reason, is more
  precise or is about something else. Empty in most cases.
- why: only if against names a fact: the reason corrected by it, e.g. 'Kleine Studien gehen schnell, größere Aufträge
  müssen Behörden oft ausschreiben'. A plain German sentence a 15-year-old understands, at most 20 words, no
  abbreviations, only what the reason or the facts state. Else empty.
- score: only if against names a fact: the score that fits the corrected reason, the same or one lower.

# Criteria
{criteria}"""
