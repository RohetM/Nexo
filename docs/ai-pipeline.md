# Nexo AI Media Intelligence Subsystem Architecture

## 1. Architectural Philosophy: AI as Ambiguity Resolver

Nexo adheres to a strict design principle: **AI should resolve ambiguity, not replace deterministic software.**

- High-confidence files identified by deterministic regex patterns never invoke AI models or incur API costs.
- When filenames are obfuscated, ambiguous, or generic (e.g. `episode.mkv`, `video_final.mp4`, `1080p_rip.mkv`), the system progressively gathers lightweight multi-modal evidence.
- The pipeline never uploads multi-gigabyte video files to cloud providers. It extracts compact, sampled representations (dialogue snippets, 16kHz mono audio, max 5 keyframes).

---

## 2. Progressive Escalation Architecture

```
                    ┌─────────────────────────┐
                    │ Deterministic Analysis  │
                    └───────────┬─────────────┘
                                │
                 Confidence >= 0.88 Threshold?
                                │
                ┌───────────────┴───────────────┐
               YES                             NO
                │                               │
        ┌───────▼───────┐             ┌─────────▼────────┐
        │  Fast Path    │             │   AI Pipeline    │
        │ (Skip All AI) │             │    Escalation    │
        └───────────────┘             └─────────┬────────┘
                                                │
                                      ┌─────────▼────────┐
                                      │  Subtitle Probe  │
                                      │ (.srt/.ass/vtt)  │
                                      └─────────┬────────┘
                                                │
                                      ┌─────────▼────────┐
                                      │  Audio Sampler   │
                                      │ (Whisper 45s)    │
                                      └─────────┬────────┘
                                                │
                                      ┌─────────▼────────┐
                                      │  Keyframe Sample │
                                      │ (Vision 5 frames)│
                                      └─────────┬────────┘
                                                │
                                      ┌─────────▼────────┐
                                      │ Candidate-Aware  │
                                      │  LLM Reasoning   │
                                      └─────────┬────────┘
                                                │
                                      ┌─────────▼────────┐
                                      │ Multi-Modal      │
                                      │ Evidence Fusion  │
                                      └─────────┬────────┘
                                                │
                                      ┌─────────▼────────┐
                                      │ 2-Tier DB Cache  │
                                      └──────────────────┘
```

---

## 3. Multi-Modal Signal Fusion Formula

The final confidence score is computed via normalized multi-factor evidence weighting:

$$\text{FinalScore} = \sum w_i \cdot c_i + \text{AlignmentBonus}$$

| Evidence Type | Weight | Source | Description |
|---|---|---|---|
| **Deterministic Filename** | 20% | `MediaFilenameParser` | Base regex token similarity |
| **Metadata Catalog** | 25% | `TMDB` / `MockMetadata` | External catalog title/year matching |
| **Subtitle Dialogue** | 25% | Embedded / External `.srt` | Character names, quotes, episode dialogue |
| **Audio Transcription** | 15% | Whisper ASR | Speech transcription of 45-second snippet |
| **Vision Analysis** | 10% | OCR / Frame Classifier | Opening title cards, logo detection |
| **Technical Properties** | 5% | FFprobe | Aspect ratio, duration, codec constraints |

### Hallucination Protection Mechanism
1. **Candidate Set Restriction**: The reasoning LLM is strictly provided with the candidate set obtained from deterministic parsing or dialogue term search.
2. **Strict Selection Validation**: If the model suggests a candidate outside the valid set, the Reasoner rejects the candidate ID (`selected_candidate_id = None`), caps confidence at `0.40`, and sets `needs_review = True`.

---

## 4. Cost Estimation & Telemetry

Nexo tracks token usage, image inference counts, and audio duration to compute per-file and total pipeline operational costs:
- Text tokens: `$0.00015 / 1k` input, `$0.00060 / 1k` output
- Keyframe vision: `$0.0025 / image`
- Whisper audio: `$0.0060 / minute`

Live telemetry metrics are exposed at `GET /api/intelligence/status` and rendered on the System Observability page.
