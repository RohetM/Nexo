from typing import List, Dict, Any, Optional
from app.ai.models import EvidenceItem, EvidenceType, ScoredCandidate
from app.core.logging import logger


class EvidenceFusionEngine:
    """Combines multi-modal evidence signals into explainable candidate confidence scores."""

    WEIGHTS = {
        EvidenceType.FILENAME: 0.20,
        EvidenceType.METADATA: 0.25,
        EvidenceType.SUBTITLE: 0.25,
        EvidenceType.TRANSCRIPT: 0.15,
        EvidenceType.VISION: 0.10,
        EvidenceType.TECHNICAL: 0.05,
    }

    @classmethod
    def fuse_evidence(
        cls,
        candidates: List[Dict[str, Any]],
        evidence_items: List[EvidenceItem],
        llm_selected_id: Optional[str] = None,
        llm_confidence: Optional[float] = None,
    ) -> List[ScoredCandidate]:
        if not candidates:
            return []

        scored_list: List[ScoredCandidate] = []

        evidence_by_type: Dict[EvidenceType, List[EvidenceItem]] = {}
        for ev in evidence_items:
            evidence_by_type.setdefault(ev.type, []).append(ev)

        for cand in candidates:
            cid = str(cand.get("tmdb_id") or cand.get("candidate_id") or cand.get("id") or "")
            title = cand.get("title", "")
            title_lower = title.lower()

            cand_evidence: List[EvidenceItem] = []
            cand_warnings: List[str] = []
            total_score = 0.0
            total_weight_applied = 0.0

            # 1. Filename score
            filename_evs = evidence_by_type.get(EvidenceType.FILENAME, [])
            if filename_evs:
                best_fn = max(e.confidence for e in filename_evs)
                # Check if candidate title is in filename evidence
                if title_lower in filename_evs[0].value.lower():
                    score_val = best_fn
                else:
                    score_val = best_fn * 0.40 # Penalty for mismatched title in filename
                total_score += score_val * cls.WEIGHTS[EvidenceType.FILENAME]
                total_weight_applied += cls.WEIGHTS[EvidenceType.FILENAME]
                cand_evidence.extend(filename_evs)

            # 2. Metadata candidate score
            meta_score = float(cand.get("score") or 0.85)
            total_score += meta_score * cls.WEIGHTS[EvidenceType.METADATA]
            total_weight_applied += cls.WEIGHTS[EvidenceType.METADATA]
            cand_evidence.append(
                EvidenceItem(
                    type=EvidenceType.METADATA,
                    source="metadata_search",
                    value=f"Metadata match for '{title}' ({meta_score:.2f})",
                    confidence=meta_score,
                    candidate_id=cid,
                )
            )

            # 3. Subtitle score
            sub_evs = evidence_by_type.get(EvidenceType.SUBTITLE, [])
            if sub_evs:
                best_sub = max(e.confidence for e in sub_evs)
                # If LLM selected this candidate or dialogue aligns
                is_match = (llm_selected_id and cid == llm_selected_id)
                sub_score = best_sub if is_match else best_sub * 0.20
                total_score += sub_score * cls.WEIGHTS[EvidenceType.SUBTITLE]
                total_weight_applied += cls.WEIGHTS[EvidenceType.SUBTITLE]
                cand_evidence.extend(sub_evs)

            # 4. Transcript score
            trans_evs = evidence_by_type.get(EvidenceType.TRANSCRIPT, [])
            if trans_evs:
                best_tr = max(e.confidence for e in trans_evs)
                is_match = (llm_selected_id and cid == llm_selected_id)
                tr_score = best_tr if is_match else best_tr * 0.20
                total_score += tr_score * cls.WEIGHTS[EvidenceType.TRANSCRIPT]
                total_weight_applied += cls.WEIGHTS[EvidenceType.TRANSCRIPT]
                cand_evidence.extend(trans_evs)

            # 5. Vision score
            vision_evs = evidence_by_type.get(EvidenceType.VISION, [])
            if vision_evs:
                best_vis = max(e.confidence for e in vision_evs)
                is_match = (llm_selected_id and cid == llm_selected_id)
                vis_score = best_vis if is_match else best_vis * 0.30
                total_score += vis_score * cls.WEIGHTS[EvidenceType.VISION]
                total_weight_applied += cls.WEIGHTS[EvidenceType.VISION]
                cand_evidence.extend(vision_evs)

            # 6. Technical score
            tech_evs = evidence_by_type.get(EvidenceType.TECHNICAL, [])
            if tech_evs:
                best_tech = max(e.confidence for e in tech_evs)
                total_score += best_tech * cls.WEIGHTS[EvidenceType.TECHNICAL]
                total_weight_applied += cls.WEIGHTS[EvidenceType.TECHNICAL]
                cand_evidence.extend(tech_evs)

            # Normalize
            normalized_score = total_score / max(0.1, total_weight_applied)

            if llm_selected_id and cid == llm_selected_id and llm_confidence:
                normalized_score = max(normalized_score, round(0.15 * normalized_score + 0.85 * llm_confidence, 4))
                cand_evidence.append(
                    EvidenceItem(
                        type=EvidenceType.LLM,
                        source="llm_reasoner",
                        value=f"LLM confirmed candidate match ({llm_confidence:.2f})",
                        confidence=llm_confidence,
                        candidate_id=cid,
                    )
                )
            elif llm_selected_id and cid != llm_selected_id:
                normalized_score = round(normalized_score * 0.40, 4) # Penalty for candidate not selected by LLM

            final_cand_score = round(max(0.0, min(1.0, normalized_score)), 4)

            scored_list.append(
                ScoredCandidate(
                    candidate_id=cid,
                    title=title,
                    media_type=cand.get("media_type", "movie"),
                    season=cand.get("season"),
                    episode=cand.get("episode"),
                    year=cand.get("year"),
                    tmdb_id=cand.get("tmdb_id"),
                    score=final_cand_score,
                    evidence=cand_evidence,
                    warnings=cand_warnings,
                )
            )

        scored_list.sort(key=lambda x: x.score, reverse=True)
        return scored_list
