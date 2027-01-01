# Changelog

## Living Prototype 2.5.4c — Scientific Source Discovery & Grammar Review (2027-01-01)
- Classical Physics pilot: 11 public-domain source excerpts, 20 editorial pairs, exact token proof, source edition and section links.
- Classic local selection and agentic single-batch contextual review; no scientific embedding or generative proposal request.
- Source-aware on-demand linguistics and cached, independent contextual grammar review (no scoring changes).
- 111 automated tests passed with mocked providers. See SPRINT_2_5_4C_NOTES.md.

## Living Prototype 2.5.4b — Retrieval and Evidence Verification (2026-12-16)
- Dedicated LangGraph Merchant retrieval, exact source proof, local playability gate and independent semantic review.
- Act/scene scoping, per-word line provenance, exact/paired/adapted labels, and persistent partial-collection notice.
- Standalone FAISS/BM25, new versioned SHA-256 JSON embedding cache; removed Community/Classic wrappers.
- Sonnet 18 remains offline; modern themes retain existing workflow.
- 102 offline tests passed with model outputs and embeddings simulated. See SPRINT_2_5_4B_NOTES.md.

## Living Prototype 2.5.4a — Agentic Foundation (2026-12-15)
- New centralized model settings with GPT-6.1 Terra default.
- Opt-in LangGraph orchestration with proposal, deterministic validation and independent contextual review; bounded retries and sidebar traces.
- Existing classic and source-grounded paths retained; on-demand linguistics interface added.
- Offline regression tests include real graph execution, retrieval libraries and Streamlit UI.
- See SPRINT_2_5_4A_NOTES.md for staging instructions and limitations.

## 1.1.2 Beta — Feedback regressions
- Fixed `spare time` grammar inference: spare = adjective, time = noun.
- Fixed `call again` grammar inference: call = verb, again = adverb.
- Added PFL accepted overrides for `earthen` and `ardent`.
- Added regression coverage for `open heart -> earthen` and `data entry -> ardent`.
- Confirmed `green room` has no bundled Standard-profile playable solution and remains rejectable as an unplayable puzzle.


## 1.0.1-beta — 2026-08-09
- Enforced Phrase Forge Lexicon exclusions consistently across every profile.
- Expanded pronoun exclusions to personal, reflexive, relative, reciprocal and indefinite forms.
- Added a bundled multi-locale proper-name corpus with conservative frequency gating.
- Explicitly blocked tester-reported proper names `ishtar` and `ishant`.
- Clarified that Expert and Teacher broaden vocabulary rarity but never enable proper names or pronouns.
- Added Admin Phrase Forge Lexicon Inspector.
- Added regression tests for `FIRST HAND`, proper names and extended pronouns.

## 1.0.0-beta — 2026-08-08
- Added Phrase Forge Lexicon profiles and curated overrides.
- Added indexed solver and validated-solution cache.
- Added PostgreSQL persistence with SQLite fallback.
- Added Beta feedback and diagnostics foundation.

## 1.1.1 Beta Phase A — Learning Layer
- Added accepted-solution Word Cards with part of speech, frequency, definition when curated, lexicon source, and Discovery points.
- Added persistent My Vocabulary notebook backed by PostgreSQL or SQLite fallback.
- Added Discovery Score and rare-vocabulary discovery count.
- Vocabulary discoveries are unique per named player across sessions, or per anonymous browser session.
- Added regression tests for learning metadata and notebook persistence.
