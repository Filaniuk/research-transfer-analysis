from report_generator.evidence.schemas import Claim, Evidence, ExtractedClaims, Passage, Verdicts
from report_generator.llm import service as llm
from report_generator.retrieval.schemas import Document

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


def extract(documents: list[Document]) -> list[Claim]:
    messages = [{"role": "system", "content": EXTRACT_PROMPT}, {"role": "user", "content": separate_pages(documents)}]
    claims = llm.complete(messages, ExtractedClaims).claims
    return [Claim(id=f"c{i}", text=claim.text, web_query=claim.web_query) for i, claim in enumerate(claims, 1)]


def verify(claims: list[Claim], documents: list[Document]) -> list[Claim]:
    """Sets status and evidence of every claim; claims the model skips stay unchecked."""
    listed = "\n".join(f"{claim.id}: {claim.text}" for claim in claims)
    messages = [
        {"role": "system", "content": VERIFY_PROMPT},
        {"role": "user", "content": f"{separate_pages(documents)}\n\n# Claims\n{listed}"},
    ]
    verdicts = {verdict.claim_id: verdict for verdict in llm.complete(messages, Verdicts).verdicts}
    return [
        claim.model_copy(update={"status": v.status, "evidence": [document_evidence(p) for p in v.passages]})
        if (v := verdicts.get(claim.id))
        else claim
        for claim in claims
    ]


def document_evidence(passage: Passage) -> Evidence:
    return Evidence(
        kind="document",
        title=passage.document,
        locator=f"{passage.document}, p. {passage.page}",
        quote=passage.quote,
        stance=passage.stance,
    )


def separate_pages(documents: list[Document]) -> str:
    parts = []
    for document in documents:
        parts.append(f"# Document: {document.name}")
        for page in document.pages:
            parts.append(f"[page {page.number}]\n{page.text.strip()}".strip())
            parts += [f"Visual ({v.kind}): {v.title}\n" + "\n".join(v.lines) for v in page.visuals]
    return "\n\n".join(parts)
