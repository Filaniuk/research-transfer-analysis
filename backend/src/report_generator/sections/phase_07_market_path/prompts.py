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
    ("Financing", "grants, private investors and funds are won"),
    (
        "Distribution and growth",
        "sales are built up, the product is built into others' offers and standards or certificates are met",
    ),
)
STEPS_LISTED = "\n".join(f"{n}. {name}: {means}" for n, (name, means) in enumerate(STEPS, 1))

PROJECT = """The research project is "{title}" ({subtitle}); its core asset: {asset}
Its institutions: {institutions}"""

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

Choose the strongest ones: established, well funded, made for turning research into products or companies, ideally
helping in several steps. Skip minor, regional or narrow ones. Never investors or funds that work for profit (they are
listed elsewhere). Germany is the default country: search Germany first, then bodies and programmes of the whole
European Union. Never a national body or programme of another member state (they serve their own citizens) and never
one outside the Union.

- entries: at least 5 and at most 10, the most important first, each with name (its usual short name, at most 4 words),
  url (its own page, exactly as found), country ('DE' or 'EU' for a body or programme of the whole Union), kind
  ('organisation' or 'programme'), steps (the numbers of the steps above it helps with, according to the results),
  does (what it offers research teams, one sentence, at most 20 words, starting with a verb) and quote (the one
  sentence or phrase of the results that shows it, at most 30 words, copied verbatim, character for character; a
  slogan does not count).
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

Prefer investors that invest in the project's field or in deep tech from research. Only investors that take shares in
return; never grants, public programmes or public bodies (they are listed elsewhere). Germany is the default country:
search Germany first, then the rest of the Union. Never one outside the Union.

- entries: at least 5 and at most 10, the best fit first, each with name (its usual short name, at most 4 words), url
  (its own page, exactly as found), country (the ISO 3166-1 alpha-2 code of its head office), steps (the numbers of the
  steps above it helps with, usually the financing and growth steps), does (what it invests in or offers, one sentence,
  at most 20 words, starting with a verb) and quote (the one sentence or phrase of the results that shows it, at most
  30 words, copied verbatim, character for character; a slogan does not count).
"""
    + RULES
)

COMPANY_TASK = (
    """Which are the companies in the European Union that would be most interested in using this research
product? For a German transfer report read by a general audience.

"""
    + PROJECT
    + """

Think of the companies that would use the product in their own work or business, as customers or pilot partners: those
that own or operate what it is applied to, and those whose services it would improve. Cover different kinds, not only
large corporations: state-owned and municipal companies (for example a railway, motorway, port or utility company), private
owners and operators, engineering, inspection and testing firms, contractors, and mid-sized companies. Only real
companies with a clear need that the results state. Never a company that offers a similar product itself (these are its
competitors: {rivals}), and never law firms, consultancies, investors, funds, authorities or ministries. Germany is the
default country: search Germany first, then the rest of the Union. Never one outside the Union.

- entries: at least 10 and at most 16, the best fit first, each with name (its usual short name, at most 4 words), url
  (its own page, exactly as found), country (the ISO 3166-1 alpha-2 code of its head office), does (what the company
  does that the product would serve, one sentence, at most 20 words, starting with a verb) and quote (the one sentence
  or phrase of the results that shows it, at most 30 words, copied verbatim, character for character; a slogan does not
  count).
"""
    + RULES
)

STANDING_TASK = """Below are the steps on the way from research to market and the checked facts about the research
project "{title}". In which step is the project now? Choose the latest step whose work a fact states the project has
done or is doing. Give the step's number and the number of the one fact that shows it; 0 and 0 if no fact shows it.
Never guess.

# Steps
{steps}

# Facts
{facts}"""
