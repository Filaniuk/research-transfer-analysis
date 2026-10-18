from report_generator.evidence import service
from report_generator.evidence.schemas import Claim, ExtractedClaim, ExtractedClaims, Passage, Verdict, Verdicts
from report_generator.retrieval.schemas import Document, Page, Visual

DOCUMENTS = [
    Document(
        name="workshop.pdf",
        pages=[
            Page(number=1, text="Kunden kaufen nicht bei Startups"),
            Page(number=2, text="", visuals=[Visual(kind="chart", title="Funding", lines=["| 2024 | 12 % |"])]),
        ],
    )
]


def test_extract_numbers_claims_from_full_context(monkeypatch):
    def complete(messages, schema):
        assert "Kunden kaufen nicht bei Startups" in messages[1]["content"]
        return ExtractedClaims(
            claims=[
                ExtractedClaim(text="Kunden kaufen nicht bei Startups", web_query=None),
                ExtractedClaim(text="RISC-V-Förderung lag 2024 bei 12 %", web_query="RISC-V Förderquote 2024"),
            ]
        )

    monkeypatch.setattr(service.llm, "complete", complete)

    assert [(c.id, c.web_query, c.status) for c in service.extract(DOCUMENTS)] == [
        ("c1", None, None),
        ("c2", "RISC-V Förderquote 2024", None),
    ]


def test_verify_sends_full_context_and_sets_status_per_claim(monkeypatch):
    def complete(messages, schema):
        prompt = messages[1]["content"]
        assert "[page 2]\n\nVisual (chart): Funding\n| 2024 | 12 % |" in prompt
        assert "c2: Funding was 12 %" in prompt
        passage = Passage(document="workshop.pdf", page=1, quote="Kunden kaufen nicht bei Startups", stance="supports")
        return Verdicts(verdicts=[Verdict(claim_id="c1", status="supported", passages=[passage])])

    monkeypatch.setattr(service.llm, "complete", complete)
    claims = [Claim(id="c1", text="Customers avoid startups"), Claim(id="c2", text="Funding was 12 %")]

    first, second = service.verify(claims, DOCUMENTS)

    assert first.status == "supported"
    assert [(e.kind, e.locator, e.stance) for e in first.evidence] == [("document", "workshop.pdf, p. 1", "supports")]
    assert (second.status, second.evidence) == (None, [])
