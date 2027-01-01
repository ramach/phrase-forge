# Phrase Forge — Living Prototype Sprint 2.5.4b
## Retrieval and Evidence Verification · Local/staging release candidate · 2026-12-16

### Goal and baseline

Extend the previously delivered 2.5.4a Agentic Foundation without changing the
basic player journey or canonical gameplay rules. This is a separate release;
2.5.4a and the older publicly hosted stable release remain untouched.

The first supported long-form source is the supplied Project Gutenberg edition
of **The Merchant of Venice**. Sonnet 18 continues using its reviewed offline
registry. General topics (quantum physics, banking reform, etc.) retain the
2.5.4a thematic generation and context-review workflow; they are not falsely
labeled source-grounded. Additional literary corpora are future work.

### New architecture

```mermaid
flowchart TD
  A[Player selects literary theme] --> B[Resolve and validate work / act / scene]
  B --> C[Hybrid Retrieval Agent]
  C --> D[FAISS cosine + BM25]
  D --> E[Rank fusion: up to 40 passages]
  E --> F[Pair Proposal Agent: 5 passages per batch]
  F --> G[Exact Text Evidence Verification]
  G --> H[Canonical local solver + name policy]
  H -->|Playable pairs only| I[Independent AI Context Review]
  I -->|Accepted| J[Deduplicate and select]
  J -->|Enough puzzles or budget exhausted| K[Publish verified collection]
  J -->|More batches available| F
  G -->|No exact evidence| H
  H -->|No playable candidates| J
  I -->|Rejected| J
  K --> L[Visible source, line mappings, separate interpretation]
```

The graph is request-local and synchronous. It does not use open-ended agent
autonomy. Scope filtering occurs before indexing. The evidence verifier and
solver are deterministic components, not LLMs. The semantic review is a separate
AI request; it may use the same model family as generation.

### What changed

| File | Responsibility |
| --- | --- |
| `retrieval_index.py` | Standalone normalized FAISS IndexFlatIP cosine search, BM25Okapi, versioned SHA-256-keyed JSON document embedding cache |
| `hybrid_retrieval.py` | Source ingestion, explicit act/scene filtering, rank fusion, bounded pair proposals |
| `evidence_verification.py` | Exact source-token and approved-inflection proof, same speech segment, deterministic passage ID and per-word line mapping, batched thematic AI review |
| `retrieval_workflow.py` | Dedicated LangGraph nodes for retrieval, proposals, exact evidence, local validation, context review, accumulation and publication |
| `literary_grounding.py` | Shared canonical grounded-puzzle validation interface |
| `living_prototype.py` | Literary Connection shows evidence type, source line range, per-word line references and separately labeled AI relationship; partial collection is visible after rerun |
| `tests/test_sprint254b.py` | 15 new offline tests for scope, proof, stage directions, review, cache, limits and Streamlit source flow |

### Textual evidence is distinct from interpretation

Every retrieved Merchant pair carries the original unchanged local passage, its
source file SHA-256 and passage SHA-256, act/scene, the source-file line range,
a mapping from each puzzle word to the attested token and its line number.
Citation lines refer to the bundled edition, not necessarily the line numbering
of a different online edition.

The deterministic evidence gate:

1. Rejects an unknown passage ID or a passage outside the current retrieved batch.
2. Requires both original tokens in the same speech segment, excluding standalone
   uppercase speaker labels and square-bracketed stage directions (including inline
   and multiline stage directions).
3. Accepts only exact tokens, the existing reviewed FORMS whitelist, or simple
   possessive normalization. No synonym substitution.
4. Labels adjacent original tokens, separated tokens in the same passage, and
   adapted forms differently; **a co-occurrence is not claimed to be a verbatim
   phrase**. This check concerns token adjacency, not exact punctuation/spacing.
5. Applies the unchanged local name policy, letter/length rules and solver,
   before a candidate is eligible for semantic review.
6. Agentic mode requests a separate AI judgment that the pair as a whole is
   meaningful in the supplied source and theme. Missing, duplicate, malformed
   or negative verdicts fail closed. Review cannot modify the verified words,
   passage, mapping or source ID.

This is exact lexical grounding plus AI-assisted interpretation, not a guarantee
of historical or linguistic accuracy. Transcript parsing is conservative and
tailored to the bundled edition; it is not a universal play/poetry parser.
The Sonnet registry retains its existing editorial checks rather than using
new AI review. Proper-name filtering remains dictionary-dependent.

### Retrieval migration

The deprecated LangChain Community and Classic wrappers are no longer used
or required. The replacement calls FAISS directly with L2-normalized vectors
and inner-product similarity for cosine search; BM25 uses rank-bm25. Ranked
hits are combined using the existing reciprocal-rank fusion method. LangChain
Core, LangChain OpenAI and LangGraph remain installed.

The document embedding cache now lives below
`data/.embedding_cache/v2-sha256/`. Cache identity includes the cache format,
embedding model and exact text. Entries are JSON vectors with finite/nonzero
checks, atomic writes and matching dimensions. No pickles or serialized FAISS
objects are loaded. User query embeddings are not persisted. Old SHA-1 entries
are deliberately not read or deleted. The first 2.5.4b run may need a fresh
embedding pass and incur additional charges; later runs reuse the new cache.
A new embedding model also creates new cache keys. The graph does not silently
fall back to unverified generation when retrieval or review fails.

References:
- https://github.com/facebookresearch/faiss/wiki/MetricType-and-distances
- https://developers.openai.com/api/docs/guides/embeddings

### Local test on Mac (Python 3.12)

Extract this release into a new folder. Do not overwrite the public app.

```bash
python3.12 -m venv .venv312
source .venv312/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
```

Use your existing private OPENAI_API_KEY configuration; do not commit secrets.

```bash
export PHRASE_FORGE_OPENAI_MODEL=gpt-6.1-terra
export PHRASE_FORGE_VERIFIER_MODEL=gpt-6.1-terra
export PHRASE_FORGE_LINGUISTICS_MODEL=gpt-6.1-terra
export PHRASE_FORGE_WORKFLOW=agentic
python -m streamlit run living_prototype.py
```

Embedding defaults to text-embedding-3-small. No model migration is required
from 2.5.4a. If Streamlit secrets explicitly override a model or workflow,
make those settings consistent. On the public app, retain the currently
tested stable release until staging succeeds.

Classic remains the default. Set PHRASE_FORGE_WORKFLOW=classic and restart to
bypass the dedicated Merchant semantic-review graph. Classic uses the new
retrieval index and exact speech evidence check but **no additional independent
semantic-review request**. For an exact rollback of all code/dependencies, use
the prior 2.5.4a ZIP.

### Suggested user tests

| Theme / action | Expected |
| --- | --- |
| Merchant of Venice | Retrieved, source-token-verified and AI-reviewed playable pairs; partial output possible |
| Merchant of Venice - Act IV | Evidence always in Act IV |
| Merchant of Venice - Act IV Scene I - mercy | Both Act IV and Scene I match; query uses mercy |
| Merchant of Venice - Act 2 Scene 3 | Arabic numbers normalize to Roman source headings |
| Merchant of Venice - Act VI | Explicit scope error, no broad fallback |
| Merchant of Venice - Scene I | Explain that an act is required |
| Sonnet 18, Source Grounded | Existing offline path, no AI/embedding requests |
| Quantum Physics, Contextually Authentic | 2.5.4a modern theme route, no literary source badge |
| Literary Connection | Exact text, source locations, exact/adapted mapping, separately labeled AI interpretation |
| Last AI workflow | Retrieve → Propose → Exact Evidence → Local Validation → Semantic Review → Accumulate → Publish |
| Repeat same theme | Cache reuse; query embedding and generation/review still may incur charges |
| Names & Places disabled | Existing exclusion policy; no AI override |
| Partial collection | Requested and actual puzzle counts displayed on Play |
| Forge, hint, definitions, roles | Existing gameplay and educational functionality |

### Cost and limits

- At most 40 retrieved passages, 5 passages per proposal request, 25 candidate
  pairs per proposal batch and 8 proposal batches. The agentic source route
  makes at most 8 proposal + 8 semantic-review requests; no review when no
  locally playable candidate exists. The graph stops when the requested number
  of unique, reviewed puzzles is attained or the retrieval budget is exhausted.
- Duplicate source pairs are excluded and scene/passage diversity is preferred
  within the examined approved set. Global optimized ranking/diversity and
  collection-level quality scoring remain future sprint work.
- Embedding requests are separate: cold document embeddings use batches of
  up to 64 source texts, and each retrieval requires a query embedding. Document
  vectors are cached; no query cache. A cold start may need the whole requested
  corpus/scope. Model output token usage is not a durable budget cap.
- On agentic retrieval/review errors the operation stops, rather than
  publishing unchecked pairs. Partial collections are returned when fewer
  than requested pass normally, not when a provider error interrupts review.
- Start by requesting 3 puzzles. There is no durable cross-user quota.
  Configure OpenAI project budget alerts and monitor usage. Never treat an
  alert as a hard monetary cap.

### QA and release checklist

- [x] 87 previous tests retained (the prior FAISS integration test migrated
  from the sunset wrappers and now exercises the additional review).
- [x] 15 new tests: exact lines and hashes, hallucinated/mismatched words,
  stage directions and speech turns, inflection labels, scope, cache isolation
  and repair, negative/duplicate/missing review, invalid/non-playable candidates,
  provider failure, batch cap, Classic route and partial-collection UI.
- [x] 102 tests passed with real LangGraph, FAISS and BM25, Python 3.12 and
  Streamlit AppTest. Embeddings and language-model outputs were simulated.
  Dependencies installed successfully; pip check showed no broken requirements.
  Only the prior pytest/AnyIO compatibility warning remained.
- [ ] Run live tests using your real OpenAI account and actual embeddings.
- [ ] Validate literary phrases and interpretation quality with human readers.
- [ ] Check desktop and phone UI and observe cold-cache latency.
- [ ] Compare cost and successful yield with 2.5.4a; keep stable public release.
- [ ] Before public deployment, test a separate staging branch/Streamlit app
  and review source distribution terms and usage controls.

Later stages: 2.5.4c contextual linguistics and independent grammar review;
2.5.4d collection ranking/quality; 2.5.4e durable telemetry, cost limits and
deployment readiness.
