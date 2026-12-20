STEPS = (
    (
        "Rights and readiness",
        "the results' rights are clarified, a patent is weighed and the technology's maturity is assessed",
    ),
    ("Validation", "research results are validated and built into a first prototype that works outside the lab"),
    (
        "Customers and pilots",
        "customers are interviewed and pilot projects run to learn who needs and pays for the product",
    ),
    ("Route to market", "a licence to an existing company or a spin-out company is chosen and set up"),
    ("Financing", "grants for founders, private investors and funds are won for the product or the company"),
    (
        "Distribution and growth",
        "sales are built up, the product is built into others' offers and standards or certificates are met",
    ),
)
STEPS_LISTED = "\n".join(f"{n}. {name}: {means}" for n, (name, means) in enumerate(STEPS, 1))

PROJECT = """The research project is "{title}" ({subtitle}); its core asset: {asset}
Its institutions: {institutions}
How it works as a whole:
{concept}
Choose for the whole project and what is new about it, never for only one of its parts."""

ENTRY = """name (its usual short name as the results write it, at most 4 words), url (the home page of its own
  website, exactly as found; never a page of another site such as a news site, a supplier, a directory or a
  consultancy; leave the entry out if the results show no page of its own site)"""

STEPS_RULE = """steps (at most 3 steps above it helps with most, the most important first, each with step (its
  number) and quote (the one sentence of its own pages or the results about it that shows this help, at most 30 words,
  copied verbatim, character for character); only steps such a sentence shows)"""

RULES = """- Report only facts the search results state.
- Plain German a 15-year-old understands; where a technical term cannot be avoided, add it to the glossary with a
  plain explanation of at most 12 words; at most 3 terms."""

BODY_TASK = (
    """Which are the most important public and non-profit bodies and programmes that help a research team bring
its results to market: ministries, funding agencies, EU programmes, universities, institutes, transfer and start-up
support organisations? For a German transfer report read by a general audience.

"""
    + PROJECT
    + """

The steps from research to market:
{steps}

Choose the strongest ones: established, well funded, currently open, made for turning research into products or
companies, that research teams or their spin-outs can apply to. Never a programme for existing companies that adopt or
digitise a technology, and never one that only funds research itself (it pays for the research, not for the way to
market). One entry per organisation: an organisation that runs several fitting programmes is one entry (kind
'organisation', url its own site) whose does names those programmes; a programme is an entry of its own (kind
'programme') only when no entry covers its organisation; never two entries of one organisation. Name the organisation
that runs the programmes, never an agency that only administers others' programmes (such as a project management
agency) and never an information or wiki page about them. Name each the way it calls itself. Never leave out the major national and EU programmes for research spin-outs the results show (for example
EXIST or the EIC programmes). Include the transfer or start-up centre of
the project's institutions and the start-up programmes of their federal state when the results show them; skip other
minor, regional or narrow ones. Never the project's own institutions or funders, and never investors or funds that work
for profit (they are listed elsewhere). Germany is the default country: search Germany first, then bodies and
programmes of the whole European Union. Never a national body or programme of another member state (they serve their
own citizens) and never one outside the Union.

- entries: up to 10, the most important first, only those the results support, each with """
    + ENTRY
    + """, country ('DE' or 'EU'
  for a body or programme of the whole Union), kind ('organisation' or 'programme'), """
    + STEPS_RULE
    + """, does (what it
  offers research teams, in German, one sentence, at most 20 words, starting with a verb) and quote (the one sentence or phrase of
  the results that shows it, at most 30 words, copied verbatim, character for character; a slogan does not count).
"""
    + RULES
)

INVESTOR_TASK = (
    """Which are the most important private investors in the European Union that finance research spin-outs
and young technology companies like the one this research could become: venture capital funds, corporate venture
capital arms, business angel networks, growth and seed funds? For a German transfer report read by a general audience.

"""
    + PROJECT
    + """

The steps from research to market:
{steps}

Prefer investors that invest in the project's field or in deep tech from research. Include the seed funds that back
research spin-outs, also public-private ones, and the venture arms of large companies in the project's field. Only
investors that take shares in return; never grants, public programmes or public bodies (they are listed elsewhere).
Germany is the default country: search Germany first, then the rest of the Union. Never one outside the Union.
These were suggested before, never list them: {tried}.

- entries: up to 10, the best fit first, only those the results support, each with """
    + ENTRY
    + """, country (the ISO 3166-1 alpha-2
  code of its head office), """
    + STEPS_RULE
    + """, does (what it invests in or offers, in German, one sentence, at most 20 words,
  starting with a verb) and quote (the one sentence or phrase of the results that shows it, at most 30 words, copied
  verbatim, character for character; a slogan does not count).
"""
    + RULES
)

COMPANY_TASK = (
    """Which are the large companies in the European Union that would be most interested in using this research
product? For a German transfer report read by a general audience.

"""
    + PROJECT
    + """

Think of the large, well-known companies that would use the product in their own work or business, as customers or pilot
partners of a university spin-out: those that build, run or depend on what the product is applied to, and those whose
products or services it would improve. Prefer the biggest and best-known ones: groups in the leading stock indices of
their country and the largest state-owned and municipal companies. One entry per corporate group, named as the parent
group (e.g. 'Deutsche Bahn', not 'DB Systemtechnik' or 'DB Regio'); never a subsidiary, business unit or regional company
of a group, and never two entries of one group. Only companies whose own pages or the results state that they do the
work the product serves. At most 3 of the same kind of business. Never small firms or start-ups. Never a company that
offers a similar product or service itself, whether listed here or not (known competitors: {rivals}), and never law
firms, consultancies, investors, funds, authorities or ministries. Germany is the default country: list German
companies first, then the rest of the Union. Never one outside the Union.
These were suggested before, never list them: {tried}.

- entries: up to 12, the best fit first, only those the results support, each with """
    + ENTRY
    + """, country (the ISO 3166-1
  alpha-2 code of its head office), does (what the company does that the product would serve, in German, one sentence, at most 20
  words, starting with a verb in the third person singular, e.g. 'Betreibt …' or 'Hält … instand') and quote (the one sentence or phrase
  of the results that shows it, at most 30 words, copied verbatim, character for character; a slogan does not count;
  never written from memory, since a quote the results do not hold drops the company).
"""
    + RULES
)

REQUOTE_TASK = """Below is the web page of "{name}". Copy the one sentence of this page that best shows what it does
here: {does}

- quote: that sentence, at most 30 words, copied verbatim, character for character, in the language of the page; empty
  if no sentence of the page shows it. Never translate, shorten, reword or write a sentence yourself.

# Page
{page}"""

STANDING_TASK = """In which step on the way from research to market is the research project "{title}" ({subtitle})
now? Below are the steps, a summary of the project's current state, the checked facts, the project page and the
project's own documents: read them first, then search the web for what they lack: a prototype used outside the lab,
pilots with customers, patents, a licence or spin-out company, investors, sales.

Always place the project on one step: the latest step whose work a fact or a search result states this project itself
has done or is doing, e.g. results tested on a real building or with a partner show step 2, an assessment of what is
new or protectable shows step 1. The funding of the research itself (a research grant, its budget or duration, a
funded research project) and goals or plans show no step. A running research project that shows nothing later is on
step 1 or 2: choose the one its results and tests best show.

- stage: the step's number, 1 to 6.
- quote: the one sentence of the facts, the project page, the documents or the search results that shows it, at most
  30 words, copied verbatim, character for character in its own language, without a source link; never translated,
  shortened or written yourself. Never quote the summary of the current state: it was written for this report and is
  no source; find the sentence it rests on.

# Steps
{steps}

# Summary of the current state (no source, never quote it)
{status}

# Facts
{facts}

# Project page {url}
{page}

# Documents
{documents}"""
