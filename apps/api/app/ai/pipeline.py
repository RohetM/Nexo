import time
import uuid
import json
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any, Callable
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import logger
from app.models.media import MediaFile, FileStatus, MediaMetadataCache
from app.models.job import IdentificationResult
from app.ai.models import (
    IntelligenceResult,
    EvidenceItem,
    EvidenceType,
    VisionContext,
    LLMResponse,
)
from app.providers.factory import (
    get_llm_provider,
    get_vision_provider,
    get_transcription_provider,
)
from app.ai.extractors.subtitles import SubtitleExtractor
from app.ai.extractors.frames import FrameSampler
from app.ai.extractors.audio import AudioSampler
from app.ai.reasoner.reasoner import IntelligenceReasoner
from app.ai.fusion.fusion_engine import EvidenceFusionEngine
from app.media.parser.filename_parser import MediaFilenameParser
from app.services.metadata_service import MetadataService


class MediaIntelligencePipeline:
    """Master AI Media Intelligence pipeline orchestrating deterministic gate, progressive evidence extraction, and fusion."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.parser = MediaFilenameParser()
        self.metadata_service = MetadataService(db=db)
        # Providers via factory. LLM and vision are OPTIONAL: when they are not
        # configured (e.g. offline local mode), the pipeline still collects real
        # local evidence (subtitles, transcription) and honestly falls back to
        # deterministic fusion + NEEDS_REVIEW — it never fabricates an AI match.
        from app.core.config import ConfigurationError
        self.llm_provider: Optional[Any] = None
        self.vision_provider: Optional[Any] = None
        try:
            self.llm_provider = get_llm_provider()
        except ConfigurationError as e:
            logger.warning(f"LLM provider not configured — running without AI reasoning: {e}")
        except Exception as e:
            logger.warning(f"LLM provider init failed — running without AI reasoning: {e}")
        try:
            self.vision_provider = get_vision_provider()
        except ConfigurationError as e:
            logger.warning(f"Vision provider not configured — skipping frame analysis: {e}")
        except Exception as e:
            logger.warning(f"Vision provider init failed — skipping frame analysis: {e}")
        # Transcription backend is config-driven ('local' offline or 'openai' cloud);
        # construction is cheap — unavailability surfaces as a clear error at transcribe time.
        self.transcription_provider = get_transcription_provider()
        self.reasoner = IntelligenceReasoner(provider=self.llm_provider) if self.llm_provider else None

    async def _recover_candidates_from_dialogue(self, sub_text: str) -> List[Dict[str, Any]]:
        """Recover metadata candidates from salient dialogue terms via REAL metadata searches.

        Generic strategy: rank words by frequency/length, ignore common stopwords,
        take the top distinct terms, and probe movie/series search. Candidates are
        strictly proposals — the fusion/review stages make the decision.
        """
        import re
        from collections import Counter

        stopwords = {
            "the", "and", "you", "that", "this", "with", "what", "your", "have", "from", "they",
            "know", "will", "just", "like", "were", "been", "into", "there", "then", "when", "would",
            "about", "could", "them", "than", "dont", "cant", "yeah", "okay", "right", "gonna",
        }
        words: List[str] = []
        for line in (sub_text or "").splitlines():
            for w in re.findall(r"[a-zA-Z']{4,}", line):
                w_lower = w.lower().strip("'")
                if w_lower in stopwords:
                    continue
                # keep capitalized words (likely names) first-class, others by frequency
                words.append(w_lower)
        if not words:
            return []
        freq = Counter(words)
        terms = [w for w, _ in freq.most_common(6) if len(w) >= 4][:3]
        candidates: List[Dict[str, Any]] = []
        for term in terms:
            try:
                m_res = await self.metadata_service.search_movies(term)
                for r in m_res[:3]:
                    candidates.append(r.model_dump())
            except Exception as e:
                logger.debug(f"Dialogue candidate search (movie, '{term}') failed: {e}")
            try:
                s_res = await self.metadata_service.search_series(term)
                for r in s_res[:3]:
                    candidates.append(r.model_dump())
            except Exception as e:
                logger.debug(f"Dialogue candidate search (series, '{term}') failed: {e}")
            if candidates:
                break
        return candidates[:5]

    async def _save_ai_result_cache(self, cache_key: str, result: IntelligenceResult):
        res = await self.db.execute(
            select(MediaMetadataCache).where(MediaMetadataCache.cache_key == cache_key)
        )
        existing = res.scalar_one_or_none()
        exp_time = datetime.now(timezone.utc) + timedelta(days=settings.AI_CACHE_TTL_DAYS)
        if existing:
            existing.data = result.model_dump()
            existing.expires_at = exp_time
        else:
            cache_entry = MediaMetadataCache(
                cache_key=cache_key,
                data=result.model_dump(),
                expires_at=exp_time,
            )
            self.db.add(cache_entry)
        try:
            await self.db.commit()
        except Exception:
            await self.db.rollback()
            res_retry = await self.db.execute(
                select(MediaMetadataCache).where(MediaMetadataCache.cache_key == cache_key)
            )
            existing_retry = res_retry.scalar_one_or_none()
            if existing_retry:
                existing_retry.data = result.model_dump()
                existing_retry.expires_at = exp_time
                await self.db.commit()

    async def analyze(
        self,
        media_file_id: int,
        force_ai: bool = False,
        progress_callback: Optional[Callable[[str, float, Dict[str, Any]], Any]] = None,
    ) -> IntelligenceResult:
        start_time = time.time()
        job_id = f"ai_{uuid.uuid4().hex[:10]}"

        # 1. Load MediaFile
        media_file = await self.db.get(MediaFile, media_file_id)
        if not media_file:
            raise ValueError(f"Media file {media_file_id} not found")

        file_id = media_file.id
        filename = media_file.filename
        file_path = media_file.file_path
        file_fingerprint = media_file.fingerprint
        file_duration = media_file.duration
        file_video_codec = media_file.video_codec
        file_extension = media_file.extension

        cache_key = f"ai_result:{file_fingerprint}:v{settings.AI_PIPELINE_VERSION}"

        # Helper for SSE progress reporting
        async def notify(stage: str, pct: float, extra: Optional[Dict[str, Any]] = None):
            if progress_callback:
                try:
                    await progress_callback(stage, pct, extra or {})
                except Exception as e:
                    logger.warning(f"SSE progress callback error: {e}")

        await notify("deterministic_parsing", 0.10, {"file": filename})

        # 2. Deterministic Parsing & Initial Candidate Search
        parsed = self.parser.parse(filename)
        det_conf = parsed.parser_confidence

        # Fetch initial metadata candidates
        candidates = []
        try:
            if parsed.media_type == "EPISODE" and parsed.title:
                s_res = await self.metadata_service.search_series(parsed.title, parsed.year)
                candidates = [r.model_dump() for r in s_res[:5]]
            elif parsed.media_type == "MOVIE" and parsed.title:
                m_res = await self.metadata_service.search_movies(parsed.title, parsed.year)
                candidates = [r.model_dump() for r in m_res[:5]]
            else:
                m_res = await self.metadata_service.search_movies(parsed.title)
                candidates = [r.model_dump() for r in m_res[:3]]
        except Exception as e:
            logger.warning(f"Candidate search error: {e}")

        # 3. Deterministic Gate Check: Skip AI if confidence is already sufficient
        if not force_ai and det_conf >= settings.AI_ANALYSIS_THRESHOLD:
            logger.info(
                f"[AI Gate] Deterministic confidence {det_conf:.2f} >= threshold {settings.AI_ANALYSIS_THRESHOLD}. Skipping AI analysis for {filename}"
            )
            await notify("completed", 1.0, {"skipped_ai": True, "confidence": det_conf})

            top_cand = candidates[0] if candidates else None
            duration_ms = round((time.time() - start_time) * 1000, 2)

            selected_cand_dict = None
            if top_cand:
                selected_cand_dict = {
                    "candidate_id": str(top_cand.get("tmdb_id") or top_cand.get("id") or "1"),
                    "title": top_cand.get("title", parsed.title),
                    "media_type": top_cand.get("media_type", "movie"),
                    "season": parsed.season,
                    "episode": parsed.episode,
                    "year": top_cand.get("year", parsed.year),
                    "tmdb_id": top_cand.get("tmdb_id") or top_cand.get("id"),
                    "score": det_conf,
                }

            mf_gate = await self.db.get(MediaFile, file_id)
            if mf_gate:
                mf_gate.scan_status = FileStatus.IDENTIFIED
            res_obj = IntelligenceResult(
                media_file_id=file_id,
                pipeline_version=settings.AI_PIPELINE_VERSION,
                provider="DeterministicParser",
                model="deterministic_regex",
                status="IDENTIFIED",
                deterministic_confidence=det_conf,
                final_confidence=det_conf,
                selected_candidate=selected_cand_dict,
                evidence=[
                    EvidenceItem(
                        type=EvidenceType.FILENAME,
                        source="deterministic_parser",
                        value=f"Parsed title: {parsed.title}",
                        confidence=det_conf,
                    )
                ],
                warnings=[],
                stages_executed=["deterministic_parse"],
                skipped_ai=True,
                duration_ms=duration_ms,
            )

            # Persist to cache
            await self._save_ai_result_cache(cache_key, res_obj)

            return res_obj

        # 4. Check AI Result Cache using media fingerprint
        cache_res = await self.db.execute(
            select(MediaMetadataCache).where(MediaMetadataCache.cache_key == cache_key)
        )
        cached_row = cache_res.scalar_one_or_none()
        if cached_row and not force_ai:
            logger.info(f"Returning cached AI intelligence result for {filename}")
            await notify("completed", 1.0, {"cached": True})
            return IntelligenceResult(**cached_row.data)

        # 5. Progressive AI Escalation
        logger.info(f"[AI Escalation] Running progressive multimodal intelligence for {media_file.filename}")
        stages_executed = ["deterministic_parse"]
        warnings: List[str] = []
        evidence_items: List[EvidenceItem] = [
            EvidenceItem(
                type=EvidenceType.FILENAME,
                source="filename_parser",
                value=f"Filename: '{media_file.filename}' (Parsed: '{parsed.title}')",
                confidence=det_conf,
            )
        ]

        # Stage 1: Subtitle Dialogue Extraction
        await notify("subtitle_analysis", 0.30)
        stages_executed.append("subtitle_analysis")
        subtitle_res = await SubtitleExtractor.extract(media_file)
        sub_text = subtitle_res.text if subtitle_res else None
        if sub_text:
            evidence_items.append(
                EvidenceItem(
                    type=EvidenceType.SUBTITLE,
                    source=subtitle_res.source,
                    value=f"Sampled {len(sub_text.splitlines())} dialogue lines from subtitle stream",
                    confidence=0.92,
                )
            )

            # Candidate recovery when deterministic parsing found nothing usable:
            # probe the metadata service with salient dialogue terms (real searches,
            # never hardcoded to specific titles).
            if candidates or det_conf >= 0.50:
                pass
            else:
                reused_candidates = await self._recover_candidates_from_dialogue(sub_text)
                if reused_candidates:
                    candidates = reused_candidates

        # Stage 2: Audio Transcription (local by default, config-driven; errors are reported, never faked)
        transcript_text = None
        if settings.ENABLE_TRANSCRIPTION:
            await notify("audio_transcription", 0.50)
            stages_executed.append("audio_transcription")
            audio_sample = await AudioSampler.sample_audio(media_file, job_id)
            if audio_sample:
                try:
                    tr_res = await self.transcription_provider.transcribe(audio_sample)
                    transcript_text = tr_res.text
                    if transcript_text:
                        evidence_items.append(
                            EvidenceItem(
                                type=EvidenceType.TRANSCRIPT,
                                source="audio_sample",
                                value=f"Dialogue: '{transcript_text[:120]}...'",
                                confidence=0.88,
                            )
                        )
                    else:
                        warnings.append("Transcription returned no speech text (audio may be non-speech).")
                except Exception as e:
                    warnings.append(f"Transcription unavailable: {e}")
                    logger.warning(f"Transcription failed for {filename}: {e}")

        # Stage 3: Video Frame Sampling & Vision
        vision_descriptions: List[str] = []
        if settings.ENABLE_VISION_ANALYSIS and self.vision_provider:
            await notify("vision_analysis", 0.70)
            stages_executed.append("vision_analysis")
            frames = await FrameSampler.sample_frames(media_file, job_id, max_frames=settings.AI_MAX_FRAMES)
            if frames:
                try:
                    v_res = await self.vision_provider.analyze_frames(
                        frames,
                        context=VisionContext(
                            filename=media_file.filename,
                            candidate_titles=[c.get("title", "") for c in candidates],
                        ),
                    )
                    vision_descriptions = v_res.descriptions
                    for desc in vision_descriptions[:3]:
                        evidence_items.append(
                            EvidenceItem(
                                type=EvidenceType.VISION,
                                source="frame_sampler",
                                value=desc,
                                confidence=v_res.confidence,
                            )
                        )
                except Exception as e:
                    warnings.append(f"Vision analysis unavailable: {e}")
                    logger.warning(f"Vision analysis failed for {filename}: {e}")

        # Stage 4: Candidate-Aware LLM Reasoning
        llm_response: LLMResponse
        if self.reasoner is None:
            # Honest offline mode: no AI reasoning configured. Do not claim a match.
            llm_response = LLMResponse(
                selected_candidate_id=None,
                confidence=0.0,
                reasoning=["LLM provider not configured — evidence fusion only."],
                supporting_evidence=[],
                contradicting_evidence=[],
                needs_review=True,
            )
        else:
            await notify("llm_reasoning", 0.85)
            stages_executed.append("llm_reasoning")
            try:
                llm_response = await self.reasoner.reason(
                    filename=media_file.filename,
                    duration_sec=media_file.duration,
                    candidates=candidates,
                    subtitle_evidence=sub_text,
                    transcript_evidence=transcript_text,
                    vision_evidence=vision_descriptions,
                    technical_info={"codec": media_file.video_codec, "container": media_file.extension},
                )
            except Exception as e:
                warnings.append(f"AI reasoning failed — needs review: {e}")
                logger.warning(f"LLM reasoning failed for {filename}: {e}")
                llm_response = LLMResponse(
                    selected_candidate_id=None,
                    confidence=0.0,
                    reasoning=[f"AI provider error: {e}"],
                    supporting_evidence=[],
                    contradicting_evidence=[],
                    needs_review=True,
                )

        # Stage 5: Multi-modal Evidence Fusion
        await notify("evidence_fusion", 0.95)
        stages_executed.append("evidence_fusion")
        scored_candidates = EvidenceFusionEngine.fuse_evidence(
            candidates=candidates,
            evidence_items=evidence_items,
            llm_selected_id=llm_response.selected_candidate_id,
            llm_confidence=llm_response.confidence,
        )

        top_scored = scored_candidates[0] if scored_candidates else None
        final_conf = top_scored.score if top_scored else llm_response.confidence
        is_identified = final_conf >= settings.AUTO_ACCEPT_CONFIDENCE and not llm_response.needs_review

        status_label = "IDENTIFIED" if is_identified else "NEEDS_REVIEW"

        # Update MediaFile scan_status
        mf_update = await self.db.get(MediaFile, file_id)
        if mf_update:
            mf_update.scan_status = FileStatus.IDENTIFIED if is_identified else FileStatus.NEEDS_REVIEW

        duration_ms = round((time.time() - start_time) * 1000, 2)
        selected_candidate_dict = None
        if top_scored:
            selected_candidate_dict = {
                "candidate_id": top_scored.candidate_id,
                "title": top_scored.title,
                "media_type": top_scored.media_type,
                "season": top_scored.season,
                "episode": top_scored.episode,
                "year": top_scored.year,
                "tmdb_id": top_scored.tmdb_id,
                "score": top_scored.score,
            }

        result = IntelligenceResult(
            media_file_id=file_id,
            pipeline_version=settings.AI_PIPELINE_VERSION,
            provider=settings.AI_PROVIDER,
            model=settings.AI_MODEL,
            status=status_label,
            deterministic_confidence=det_conf,
            ai_confidence=llm_response.confidence,
            final_confidence=final_conf,
            selected_candidate=selected_candidate_dict,
            evidence=evidence_items,
            warnings=list(llm_response.contradicting_evidence) + warnings,
            stages_executed=stages_executed,
            skipped_ai=False,
            estimated_cost_usd=0.0,
            duration_ms=duration_ms,
        )

        # Save AI Result to MediaMetadataCache
        await self._save_ai_result_cache(cache_key, result)

        # Auto-sync ReviewItem for human-in-the-loop review queue
        try:
            from app.services.review_service import ReviewService
            review_service = ReviewService(self.db)
            await review_service.get_or_create_review_item(file_id)
        except Exception as rev_err:
            logger.warning(f"Could not auto-sync review item for {file_id}: {rev_err}")

        # Cleanup temporary frames & audio
        FrameSampler.cleanup_frames(job_id)

        await notify("completed", 1.0, {"final_confidence": final_conf, "status": status_label})
        logger.info(
            f"[AI Complete] {filename} -> Status: {status_label} (Conf: {final_conf:.2f}, Duration: {duration_ms}ms)"
        )
        return result
