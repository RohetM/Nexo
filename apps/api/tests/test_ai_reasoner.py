import pytest
from app.ai.reasoner.reasoner import IntelligenceReasoner
from app.ai.providers.base import LLMProvider
from app.ai.models import LLMRequest, LLMResponse


@pytest.mark.asyncio
async def test_reasoner_hallucination_protection():
    # Provider that tries to invent a candidate ID not in supplied set
    class HallucinatingProvider(LLMProvider):
        async def is_available(self) -> bool:
            return True

        async def analyze(self, request: LLMRequest) -> LLMResponse:
            return LLMResponse(
                selected_candidate_id="FAKE_HALLUCINATED_ID_9999",
                confidence=0.99,
                reasoning=["Hallucinated certainty."],
            )

    reasoner = IntelligenceReasoner(provider=HallucinatingProvider())
    res = await reasoner.reason(
        filename="video.mkv",
        duration_sec=3000,
        candidates=[{"candidate_id": "1396", "title": "Breaking Bad"}],
    )

    # Hallucinated ID must be stripped and flagged for review
    assert res.selected_candidate_id is None
    assert res.needs_review is True
    assert res.confidence <= 0.40
    assert any("not present in supplied candidate set" in c for c in res.contradicting_evidence)
