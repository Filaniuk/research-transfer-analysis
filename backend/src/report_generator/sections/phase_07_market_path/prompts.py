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

BODY_FOCUSES = (
    """German ones for the whole country: federal ministries and agencies with their start-up and transfer programmes
(for example EXIST), foundations and other non-profit support organisations""",
    """German ones near the project: the start-up programmes and agencies of the federal states its institutions are in,
and the transfer or start-up centres of these institutions""",
    """those of the whole European Union: its programmes and agencies (for example the EIC programmes), its innovation
communities and non-profit networks for research spin-outs, also those for the project's own field""",
)
INVESTOR_FOCUSES = (
    """seed and venture capital funds that back research spin-outs and deep tech, also public-private funds and funds of
universities or research organisations""",
    """investors in the project's own field: specialised funds, the venture arms of large companies in this field and
business angel networks""",
)
COMPANY_FOCUSES = (
    "companies with their head office in Germany",
    "companies with their head office in another country of the European Union",
)
BODY_TASK = (
    """Which are the most important public and non-profit bodies and programmes that help a research team bring
its results to market: ministries, funding agencies, EU programmes, universities, institutes, transfer and start-up
support organisations? For a German transfer report read by a general audience.

"""
    + PROJECT
    + """

The steps from research to market:
{steps}

This search looks only for {focus}. Other searches find the rest.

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
for profit (they are listed elsewhere). Never a national body or programme of another member state (they serve
their own citizens) and never one outside the Union.
These were suggested before, never list them: {tried}.

- entries: go through every result before you answer and list all that fit, 5 to 10 where the results support that
  many, the most important first, each with """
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

This search looks only for {focus}. Other searches find the rest.

Prefer investors that invest in the project's field or in deep tech from research. Only investors that take shares in
return; never grants, public programmes or public bodies (they are listed elsewhere).
Germany is the default country: search Germany first, then the rest of the Union. Never one outside the Union.
These were suggested before, never list them: {tried}.

- entries: go through every result before you answer and list all that fit, 5 to 10 where the results support that
  many, the best fit first, each with """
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

Think of the large, well-known companies whose own staff would use the product in their main business, as customers or
pilot partners of a university spin-out: those that build or run what the product is applied to and answer for it, and
those whose own products it would improve. Never one that only serves such companies, e.g. by cleaning, guarding,
catering, renting or equipping their buildings, and never one that only buys or uses the finished thing the product
helps to make: a tool for testing trains serves train makers and their suppliers, not travel agencies. First decide which
kinds of business have by far the most use for the product, one to three of them, and search only for these. Search for the largest companies of this kind by the name of the business
alone, e.g. 'größte Autobahnbetreiber Deutschland' or 'largest railway operators Europe', never country by country, then
for the single ones; the
product, its technology and its topic never belong in a search, since hardly any company writes about them. Prefer the biggest and best-known ones: groups in the leading stock indices of
their country and the largest state-owned and municipal companies. One entry per corporate group, named as the parent
group (e.g. 'Deutsche Bahn', not 'DB Systemtechnik' or 'DB Regio'); never a subsidiary, business unit or regional company
of a group, and never two entries of one group. Only companies whose own pages or the results state that they do the
work the product serves. Never small firms or start-ups. Never a company that
offers a similar product or service itself, whether listed here or not (known competitors: {rivals}), and never law
firms, consultancies, investors, funds, authorities or ministries. Never one outside the Union.
This search looks only for {focus}. Another search finds the rest.
These were suggested before, never list them: {tried}.

- entries: go through every result before you answer and list all that fit, 8 to 14 where the results support that
  many, fewer rather than one that fits less, the best fit first, each with """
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

CLAIM_TASK = """A German transfer report lists "{name}" as {role}. The report may say about it only what the texts
below state.

- fits: false only if the texts show an organisation of another kind, for example one that got onto the list because
  its name or page shares a word with the subject, {doubt}or if none of them says what it does. True in every other case, also
  when the texts are short.
- does: what "{name}" does in this role, in German, one sentence, at most 20 words, starting with a verb in the third
  person singular, e.g. 'Betreibt …' or 'Investiert in …'. Its main work, not a detail of it. Only what the texts
  state; never that it uses or needs something they do not mention. Plain German a 15-year-old understands.

# Quote
{quote}

# The passage it stands in
{passage}

# Start of the page linked for it
{page}"""

PUBLIC_ROLE = """a public or non-profit body or programme that helps research teams or young companies bring results to
market, with money, advice or contacts, here for this research product: {asset}"""
BODY_DOUBT = """a body that by its own words supports only one field the product does not belong to, e.g. only
  environmental protection for a medical product, """
INVESTOR_ROLE = "a private investor that takes shares in young technology companies"
COMPANY_ROLE = "a large company that could be a customer or pilot partner for this research product: {asset}"
COMPANY_DOUBT = """a company whose main business is another one than the product serves, for example one that only
  cleans, guards, caters for, rents or equips the places where it would be used, """

STEPS_SHOWN = """A running research project is in step 1 as long as nothing shows more: a sentence on the research it
is doing or on its first results shows that. Results that were built or tested show step 2, e.g. working software, two
models coupled and compared, a prototype, or tests on a real building or with a partner. The steps from 3 on need a
sentence on exactly that work."""

STANDING_TASK = (
    """In which step on the way from research to market is the research project "{title}" ({subtitle})
now? Below are the steps, a summary of the project's current state, the checked facts, the project page and the
project's own documents: read them first, then search the web for what they lack: a prototype used outside the lab,
pilots with customers, patents, a licence or spin-out company, investors, sales.

Always place the project on one step: the latest step whose work a fact or a search result states this project itself
has done or is doing. """
    + STEPS_SHOWN
    + """ The funding of the research itself (a research grant, its budget or duration, a funded research project) and
goals or plans show no step.

- stage: the step's number, 1 to 6.
- quote: the one sentence of the facts, the project page, the documents or the search results that shows it, at most
  30 words, copied verbatim, character for character in its own language, without a source link; never translated,
  shortened or written yourself. A full sentence that says by itself what the project has done or is doing; never a
  heading, a date or a note such as 'None at present.', which means nothing without the place it stands in. Never
  quote the summary of the current state: it was written for this report and is no source; find the sentence it rests
  on.
- others: every other step such a sentence shows, also the later ones you are less sure of, each with its stage and its
  own quote by the same rules; each is checked on its own.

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
)

STANDING_AGAIN = """{task}

# Search results
{results}

# Your earlier answer, rejected
Step {stage}, quote "{quote}". Why it was rejected: {objection}. Answer again with another sentence that shows what
this project itself has done or is doing, and the step that sentence shows."""

FIT_TASK = (
    """A report says that the research project "{title}" is now in step {number} on the way from research to market, and
gives a quote for it. Does the quote below show that?

"""
    + STEPS_SHOWN
    + """

- fits: true only if the quote, read where it stands, says something this project itself has done or is doing that
  shows this step by the rules above. False for a heading, a date, an empty note such as 'None at present', a goal, a
  plan, the funding of the research or a statement about others.
- reason: why, at most 20 words.
- summary: where the project stands now, for a reader who knows nothing about it: 1 or 2 short, plain German
  sentences, at most 30 words in total, e.g. 'Ein erster Prototyp läuft im Labor. Das Team prüft ihn gerade an einer
  echten Brücke.' Only what the quote and its passage state, nothing planned as if it were done, and never that
  something is missing, untested or not done yet, unless the passage says so. No jargon, no names of tools, no step
  number.

# Steps
{steps}

# Quote
{quote}

# The passage it stands in
{passage}"""
)
