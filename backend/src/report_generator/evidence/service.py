import re
import unicodedata

from report_generator.evidence import prompts
from report_generator.evidence.schemas import Claim, Evidence, ExtractedClaims, Passage, Verdicts
from report_generator.llm import service as llm
from report_generator.retrieval.schemas import Document


def extract(documents: list[Document]) -> list[Claim]:
    messages = [
        {"role": "system", "content": prompts.EXTRACT_PROMPT},
        {"role": "user", "content": separate_pages(documents)},
    ]
    claims = llm.complete(messages, ExtractedClaims).claims
    return [Claim(id=f"c{i}", text=claim.text, web_query=claim.web_query) for i, claim in enumerate(claims, 1)]


def verify(claims: list[Claim], documents: list[Document]) -> list[Claim]:
    """Sets status and evidence of every claim; claims the model skips stay unchecked."""
    listed = "\n".join(f"{claim.id}: {claim.text}" for claim in claims)
    messages = [
        {"role": "system", "content": prompts.VERIFY_PROMPT},
        {"role": "user", "content": prompts.VERIFY_INPUT.format(documents=separate_pages(documents), claims=listed)},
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


def plain(text: str) -> str:
    """Letters and digits only, lower case: a quote still matches its source across PDF line breaks, hyphenation,
    ligatures, quote marks and dashes."""
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text).casefold())
