from typing import List, Dict, Any, Optional
from app.ai.providers.base import LLMProvider
from app.ai.models import LLMRequest, LLMResponse
from app.core.logging import logger


class IntelligenceReasoner:
    """Candidate-aware LLM reasoning layer with strict hallucination protection."""

    def __init__(self, provider: LLMProvider):
        self.provider = provider

    async def reason(
        self,
        filename: str,
        duration_sec: Optional[float],
        candidates: List[Dict[str, Any]],
        subtitle_evidence: Optional[str] = None,
        transcript_evidence: Optional[str] = None,
        vision_evidence: Optional[List[str]] = None,
        technical_info: Optional[Dict[str, Any]] = None,
    ) -> LLMResponse:
        request = LLMRequest(
            filename=filename,
            duration_sec=duration_sec,
            candidates=candidates,
            subtitle_evidence=subtitle_evidence,
            transcript_evidence=transcript_evidence,
            vision_evidence=vision_evidence,
            technical_info=technical_info,
        )

        response = await self.provider.analyze(request)

        # Strict Hallucination Protection:
        # Validate that selected_candidate_id strictly exists within the supplied candidates list!
        valid_candidate_ids = {
            str(c.get("tmdb_id") or c.get("candidate_id") or c.get("id"))
            for c in candidates
            if c.get("tmdb_id") or c.get("candidate_id") or c.get("id")
        }

        if response.selected_candidate_id and response.selected_candidate_id not in valid_candidate_ids:
            logger.warning(
                f"LLM hallucinated candidate ID '{response.selected_candidate_id}' outside supplied list {valid_candidate_ids}. Rejecting match."
            )
            response.selected_candidate_id = None
            response.needs_review = True
            response.contradicting_evidence.append("Model proposed candidate ID not present in supplied candidate set.")
            response.confidence = min(response.confidence, 0.40)

        return response
