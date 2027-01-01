# Phrase Forge — Living Prototype Sprint 2.5.4a
## Agentic Foundation · Local/staging release candidate · 2026-12-15

### Goal
Build a narrowly scoped, testable multi-agent foundation without changing the
approved player experience or delegating gameplay authority to an LLM.

Baseline: the user's tested `phrase_forge_sprint2_5_3b1.zip`, including the
original Merchant of Venice source, the indexed lexicon/solver, playable curated
and AI collections, responsive Streamlit UI, and contextual learning cards.

### What's delivered

- `model_config.py`: centralized models for generation, verification, linguistics,
  and embeddings. Default text model is `gpt-6.1-terra`, the documented migration
  target for the retired `gpt-5-mini` as of December 2026. Embeddings still use
  `text-embedding-3-small`; no forced reindex.
- `agentic_workflow.py`: actual LangGraph StateGraph, typed request-local state,
  conditional routing, bounded attempts, and a compact execution trace.
- `ai_puzzle_generator.PuzzleAgents`: separate proposal, mandatory local
  validation, independent context review and result assembly interfaces. The
  same task functions serve Classic and Agentic modes.
- `linguistics_agent.py`: an on-demand adapter to the existing cached word and
  contextual-card functions, with its own optional model override. It is not
  yet an independently orchestrated linguistics subgraph.
- Existing AI collection integration and source-grounded path; new optional
  diagnostic expander in the sidebar. No new chart, navigation step or scoring rule.

### Architecture

```mermaid
flowchart TD
    U[Player requests AI puzzle or collection] --> F{Configured workflow}
    F -->|classic| C[Existing bounded loop]
    F -->|agentic| G[LangGraph controller]
    C --> P[Proposal agent]
    G --> P
    P --> D[Deterministic source policy and local solver]
    D -->|Rejected; attempts remain| P
    D -->|Playable themed puzzle| V[Context verification agent]
    D -->|Playable unthemed puzzle| A[Accept and play]
    V -->|Approved| A
    V -->|Rejected; attempts remain| P
    D -->|Budget exhausted| X[No puzzle returned]
    V -->|Budget exhausted| X
    U -->|Source Grounded mode| R[Existing literary grounding service]
    R -->|Exact evidence + solver validation| A
    A -->|Player requests learning| L[Linguistics interface and SQLite cache]
```

The AI context verdict is a separate API request, potentially using the same
model. It is not documentary proof. Sonnet 18 remains editorially grounded and
offline; Merchant of Venice uses hybrid retrieval and exact source-token checks.
In agentic mode, the source-grounded service is a graph node; it has not been
split into separate retrieval, evidence verification and ranking agents yet.

The local solver and name policy remain the authority for accepted forged
words, solutions, hints, difficulty and scoring. Agentic puzzles require English
validation. Source-grounded phrases retain their existing longer-answer rule
(maximum of total source letters minus two and the original minimum). No
automatic enrichment on puzzle generation or ordinary Streamlit reruns.

### Run locally on Mac (Python 3.12)

Extract the ZIP into a **new** directory, not over the existing public release.
From the extracted folder:

```bash
python3.12 -m venv .venv312
source .venv312/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
```

Use your existing API key from your environment or a private
`.streamlit/secrets.toml`; never commit the key to Git or paste it into chat.

```bash
export PHRASE_FORGE_OPENAI_MODEL=gpt-6.1-terra
export PHRASE_FORGE_VERIFIER_MODEL=gpt-6.1-terra
export PHRASE_FORGE_LINGUISTICS_MODEL=gpt-6.1-terra
export PHRASE_FORGE_WORKFLOW=agentic
python -m streamlit run living_prototype.py
```

If using existing Streamlit secrets, replace any explicit old model ID with
the new ID there too. Environment and secrets should agree. The example
secrets file intentionally contains no real key. The optional role-specific
overrides inherit the generation model if unset. Keep any previous
`PHRASE_FORGE_EMBEDDING_MODEL` setting unchanged unless intentionally rebuilding
the embedding cache.

Choose `PHRASE_FORGE_WORKFLOW=classic` (default) and restart Streamlit to revert
the orchestration. There is no silent fallback from agentic to classic on
errors, to avoid unexpected additional API calls.

Model documentation:
- https://developers.openai.com/api/docs/deprecations
- https://developers.openai.com/api/docs/models/gpt-6.1-terra
- https://docs.langchain.com/oss/python/langgraph/

### Test plan

| Test | Expected result |
|---|---|
| Random curated puzzle and manual BLIND RAGE / ABRIDGE | Local play; no API call |
| Unthemed AI puzzle | Propose → local validation → publish; verification skipped |
| Quantum physics, banking reform, consulting or wildlife | Natural pair reviewed in the selected theme; local solutions required |
| Sonnet 18, Source Grounded | Exact line, permitted grammatical adaptation, playable word, no API call |
| Merchant of Venice, Act IV | Retrieved passage + act/scene; exact evidence and dynamic minimum |
| Requested collection of 3, 5 or 10 | Unique playable items; clearly label partial output |
| Names & Places disabled | Reject known names in source/solutions; no AI bypass |
| Word Card, Explore meaning in context | On-demand enrichment and model-aware contextual cache; unverified labels |
| AI errors | Stop provider-failed agentic requests; do not publish unreviewed puzzles |
| Sidebar Last AI workflow | Safe steps/status/reasons/durations for the last selected AI puzzle (or failure) |
| Refresh/replay, switching themes | No automatic AI call on ordinary rerun; no widget-key exceptions |

### Cost and safety controls

- Agentic single-puzzle path allows at most five candidate attempts by default
  (a caller may request 1–10); themed candidates may trigger one review each,
  only after passing the local solver. Thus at most ten model requests in the
  default single-puzzle path. The agentic OpenAI client disables SDK retries and
  has a 60-second request timeout.
- A non-grounded collection keeps the existing outer cap of twice the requested
  count, with two attempts per item. In the worst case for 10 requested puzzles,
  there could be 40 proposal + 40 review calls. Start with 3 puzzles when testing.
  The source-grounded path retains its existing retrieval limits (up to eight
  five-passage proposal batches and separate embedding work).
- These are request/attempt limits, not token limits or a global monetary budget.
  The living prototype does not have a durable cross-user quota; configure project
  API budget alerts and limits separately. Never assume an alert is a hard cap.
- Each trace records approved step names, statuses, durations and model IDs
  for ordinary graph calls; it does not store prompt/response text, API keys,
  words/answers or retrieved passages. Source-grounded runs are summarized as a
  single delegated operation, not an exact count of underlying API calls. No
  LangSmith tracing, external observability service or checkpointer is configured
  by this application. Sidebar traces are ephemeral, not a production audit log.

### Release checklist

- [x] Retain stable phrase bank, source material, name policy and solver.
- [x] Migrate text model defaults and sample configuration.
- [x] Add backward-compatible classic route and opt-in LangGraph route.
- [x] Add regression coverage using real LangGraph, local dictionaries, real
  FAISS/BM25 with fake embeddings and simulated model responses, and Streamlit AppTest.
- [x] 87 tests passed (74 existing + 13 new) on Python 3.12 with LangGraph 1.3.3, Streamlit 1.68.0, OpenAI SDK 2.54.0 and FAISS 1.16.1.
  Dependency warnings: LangChain Community has an announced sunset; its current FAISS/BM25 integration still works in these tests. The existing embedding cache uses a legacy SHA-1 key encoder; plan a versioned cache migration with the retrieval work. A pytest/AnyIO compatibility warning also remains. No live API calls were made.
- [ ] Test with your actual OpenAI project/key: model access, latency, cost, output quality.
- [ ] Test phone and Mac interactions via your local Streamlit browser.
- [ ] Validate using a separate staging app or branch before switching the public URL.
- [ ] Review error rates, partial collections and actual request/token cost.

### Known limitations and future work

The lexicon/name dictionaries are still imperfect. Exact textual evidence does
not by itself guarantee that two words form a natural historical phrase.
The contextual explanations remain AI-assisted and unverified; they do not
override the role-quiz answer key. The linguistic interface is deliberately
not an autonomous graph yet. Source retrieval is delegated to the existing
service. Evaluation coverage uses simulated AI and deterministic embeddings;
live API behavior, actual embedding quality, Mac-specific wheels and public
Streamlit deployment require independent validation.

Keep the current hosted 2.5.3b.1 version available while staging this pilot.
Once local/staging tests succeed, we can incrementally introduce dedicated
retrieval/evidence agent interfaces, independent linguistic verification,
collection-level quality/deduplication and operational usage telemetry in
later 2.5.4 increments. Preserve the simple discovery experience.
