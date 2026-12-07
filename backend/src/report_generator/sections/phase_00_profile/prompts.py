TOPICS = {
    "name": "the official project name and its acronym",
    "period": "start and end month of the project",
    "funding": "the funding body, the programme and the funding code",
    "budget": "the total budget or the funding amount",
    "coordinator": "the institution that coordinates the project",
    "partners": "the universities, institutes and companies that take part, named as partner, member or recipient of "
    "the funding; never ones only thanked, cited or consulted",
    "team": "the people who lead or work in the project, with their role and institution",
    "website": "the project's own web page",
    "goals": "the goals the project states for itself",
    "outputs": "results the project itself produced or will produce: publications, datasets, software, prototypes, "
    "events; with the year",
    "status": "the current state and progress of the project, with its date",
}

DOCUMENTS_TASK = """Read the documents a user uploaded about a research project, which they call "{title}", and collect
the facts about the project itself for its fact sheet.

- documents: every document below, none left out, each with its name exactly as given, what kind it is ('proposal',
  'report', 'paper', 'presentation', 'website' or 'other'), what it is about in at most 12 words, and own: true only if
  it is mainly about this project itself (its proposal, reports, slides, its own papers or page); false if it is
  background the user added about other projects, companies, products or the field, e.g. a competitor's business
  model, a market study, a paper by others or a briefing on the field, also when it mentions this project.
- facts: every fact about the project on these topics, one entry per fact: topic, the value in short, source (the
  document name and page) and quote (the sentence stating it, copied verbatim from the document):
{topics}
- The project page below is the project's own source and outranks the documents: take every fact it states, e.g. the
  period, the project lead, the institutions, the funding and every partner it lists, each with its line from the page
  as the quote and the page's URL as the source.
- Facts only from the project page and the documents about this project itself, never from background documents: the
  authors of a paper by others or the staff of another company are not the project's team.
- One fact per person, partner, goal and result, each with the sentence or list line that names it; never combine
  several sentences into one quote.
- Write each name as the documents do; never complete an initial to a first name: the author line 'Fröhlich, D.'
  gives 'D. Fröhlich'.
- Leave out a topic the documents do not state; never write 'not stated' or guess.
- Only what the documents state about this project. Methods and experiments are not project facts; a dataset, tool or
  work of others that the project only uses is not one of its outputs.

# Project page {url}
{page}

# Documents
{documents}"""

DOCUMENTS_AGAIN = """Your answer lists no document. Answer again: every document above with its own flag, and every fact
the project page and the project's own documents state."""

WEB_TASK = """Complete the fact sheet of the research project "{name}" for a German research report. The documents
already state the facts below; find the missing ones on the web.

- Missing topics:
{gaps}
- Also look for newer outputs and the current status: the documents may be older than today.
- Start with the project page below, given in full: it is the project's own source, so take every fact it states on
  any topic, even one the documents already cover (e.g. the project leads). Then search the web for the missing
  topics, e.g. the funding body, the participating institutions and their publication lists.
- facts: one entry per fact: topic (one of {topic_names}), the value in short, source (the URL) and quote (the sentence
  stating it, copied verbatim from the project page or the search results). One fact per person, partner, goal and
  result; never combine several sentences into one quote.
- Only facts about this project, never your own knowledge; leave out what you cannot find. A dataset, tool or work of
  others that the project only uses is not one of its outputs.

# Known facts
{known}

# Project page {url}
{page}"""

CHECK_TASK = """Check the fact sheet of the research project "{name}". Each fact below comes with the sentence it was
taken from. Reject a fact only if that sentence clearly contradicts it or is about something else; keep it when the
sentence supports it, even if details such as a programme, a code or a role are missing.

Reject, for example:
- a partner that is only thanked for discussions or advice, cited, or that only gave access or data;
- an output that the project only uses, or that others made;
- a goal, status or result that the sentence attributes to another project;
- a value the sentence does not contain.

Keep, for example:
- funding: a sentence thanking a body for financial support of the project, or saying it supported or funded it;
- coordinator and partners: the institution the project's own documents or page name as theirs, e.g. on the title
  page, in the affiliations or as participating institutions;
- team: a person named as lead, member or author of the project's own documents or page;
- outputs: the project's own papers and presentations, and what they say the project built.

The topics mean:
{topics}

List only the rejected facts, each with its number and a short reason; an empty list if all hold.

# Facts
{facts}"""

SHEET = """Documents:
{documents}

Project page: {website}

Facts, each checked against its source (topic: value [source] "quote"):
{facts}

Not found in the documents or on the web: {gaps}"""
