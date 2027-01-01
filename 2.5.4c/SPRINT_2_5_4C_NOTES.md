# Phrase Forge — Living Prototype Sprint 2.5.4c
## Source-backed scientific discovery and independently reviewed contextual grammar

**Release candidate · January 1, 2027**

### Goal
Make a puzzle a doorway to an authentic scientific reading, just as the
Merchant of Venice workflow connects words to passages in a play. Keep ordinary
gameplay, names policy, canonical validation, and the fast 2.5.4b workflow
unchanged. This release adds a bounded Classical Physics pilot, not a general web
citation engine.

### What to expect

From Home → Generate AI Puzzle or Create Your Own Discovery Collection:

1. Enter **Classical Physics** and keep **Contextually Authentic** (or select
   **Source Grounded**). Classical Mechanics and Newtonian Mechanics are also
   recognized; they use the mechanics subset of the source library.
2. Start a single puzzle or a collection of 3, 5 or 10. The requested difficulty
   is a source-length preference; the same grounded length floor and
   dictionary/letter checks remain mandatory.
3. Expand **Scientific source passage** on Play or the solved-word discovery
   screen. It shows a brief excerpt, author/work, edition, section, exact
   original words, the relationship, and a link to the underlying edition.
   Excerpt fragments omit surrounding text; there are no invented page or
   original line numbers. The original excerpt and the generated explanation
   remain distinct.
4. Expand **Explore meaning in context** and select **Identify contextual meaning
   with AI**. The linguistics agent sees the excerpt and explains the actual use
   of the pair, including syntax, specific roles and subject-matter meaning.
5. Optionally select **Review contextual grammar with AI**. A distinct AI call
   assesses the card's grammatical roles, structure, meaning and example.
   Results are cached, keyed to the explanation, evidence, topic, and reviewer
   model. A negative review shows “needs revision” and an explanation; it does
   not silently amend the card or grant/withdraw bonus points.

### Source examples (real locally validated gameplay)
| Pair | Possible forged answer | Source |
| --- | --- | --- |
| RIGHT LINE | INHERIT | Newton, *Principia*, 1729 translation, Law I |
| EQUAL TIME | EMULATE | Galileo, *Dialogues Concerning Two New Sciences*, 1914 translation, Third Day |
| FLUID MASS | DUALISM | *Encyclopædia Britannica*, 1911, Hydromechanics |
| DEEP WATER | REPEATED | *Encyclopædia Britannica*, 1911, Wave |
| BOILING WATER | LIBERATION | *Encyclopædia Britannica*, 1911, Heat |
| OTHER SURFACE | CHARTREUSE | *Encyclopædia Britannica*, 1911, Friction |

A source pair is not necessarily a verbatim phrase. For instance, EQUAL TIME
comes from the same clause containing “equal intervals of time”; the UI labels
that relationship as paired in the passage, not as a direct quote. The example
answer is not the sole valid solution.

### Source registry
`data/classical_physics_sources.json` contains 11 short public-domain excerpts
and 20 editorial candidate pairs, with links to the referenced historical
editions on Wikisource. The Newton excerpt uses the 1729 Motte translation,
with the long s normalized; Galileo uses the 1914 Crew/De Salvio translation.
Other excerpts are from the 1911 Encyclopædia Britannica. They concern motion,
momentum, gravitation, elastic strain, waves, fluids, surface tension, heat, and
friction. These are **historical texts**, not a modern scientific textbook;
AI contextual explanations should identify historical usage where relevant.
All passages were checked against the linked text during preparation.
The source registry is versioned with the project. A corpus checksum is a
fingerprint of the local registry, not of the complete original works. The
passage checksum identifies the exact locally stored excerpt.

### Workflow

```text
Supported theme —> local scientific registry (rotating source order)
                  —> reviewed editorial candidate pairs
                  —> exact token proof, same passage
                  —> lexicon, rules and solution gate
                  —> optional agentic independent contextual AI review
                  —> unique passage-diverse collection or single puzzle
                  —> on-demand contextual card
                  —> optional separate AI grammar review
```

- **Classic**: zero API calls for the scientific puzzle itself; editorial
  relation + deterministic evidence and solver validation.
- **Agentic**: the existing LangGraph source workflow checks editorial proposals
  locally before making a single batched contextual-review API call for the
  current small corpus. No generation or embedding call for the scientific pilot.
  Unapproved, missing, malformed or duplicated verdicts never publish.
- **Both**: contextual card enrichment and grammar review are optional distinct
  calls, requested by the player, cached thereafter. Reruns do not trigger AI.
- Merchant continues to use hybrid FAISS/BM25 with model proposals and review;
  Sonnet 18 retains its offline path. Unsupported themes retain existing thematic
  and contextually authentic AI generation without a fabricated source. Explicit
  Source Grounded mode for an unsupported theme errors clearly.
- A collection may be partial when the independent reviewer or local lexicon
  rejects some items. The existing partial-count notice remains.

### Run locally

Extract this ZIP into a fresh folder; keep the tested 2.5.4b folder and hosted
release as rollback. Use Python 3.12 (your existing environment is fine).
No new dependencies were added.

```bash
python3.12 -m pip install -r requirements.txt
python3.12 -m pytest -q
export PHRASE_FORGE_WORKFLOW=agentic
python3.12 -m streamlit run living_prototype.py
```

Preserve your own configured OPENAI_API_KEY, model overrides and existing
Streamlit secrets. For an API-free generation comparison, set
`PHRASE_FORGE_WORKFLOW=classic`; an API key is still needed to enrich/review
grammar. The separate reviewer uses the existing
`PHRASE_FORGE_VERIFIER_MODEL` override, falling back to the base model.
No credentials, local databases or generated embedding caches are shipped.

### Test checklist

- [ ] Classic: 10 Classical Physics puzzles, all with source cards; verify
  references, source word mapping, and answer grading.
- [ ] Agentic: create 3, then 10 puzzles; inspect Last AI workflow for zero
  generation calls and one semantic-review call (when candidates are playable).
  A partial collection is acceptable if not all candidates are approved.
- [ ] Try different physics puzzles; compare source section, exact vs paired
  wording, and contextual roles against the original text.
- [ ] Request contextual grammar review, refresh/rerun, and confirm it is cached.
- [ ] Validate Sonnet 18, Merchant of Venice act/scene, Quantum Physics,
  an ordinary theme, random curated and manual gameplay.
- [ ] Retest using a mobile-width browser; source panel should remain a compact
  expander. Check reference links and no fake source line numbers.
- [ ] Keep stable public deployment until local/live provider tests are complete.

### Verification and limitations

111 automated tests pass (real local solver, actual LangGraph, retrieved
historical excerpts, Streamlit AppTest, simulated AI responses). One dependency
deprecation warning from AnyIO's pytest plugin. No live OpenAI API request or
physical-phone browser test was performed. The precise number of reviewed
puzzles and real latency depend on the configured model. The source coverage is
intentionally small; adding arbitrary new subjects requires an authenticated
source collection and evidence checks, not asking AI to invent a citation.
To expand the registry, procure rights-cleared primary passages with exact
edition and section references, verify original-token evidence, add reviewed
pairs and solution tests, and extend retrieval batching once the small
25-candidate batch bound is exceeded. Generic contextual meaning remains an
AI interpretation, not a scholarly or dictionary certification. Proper-name
lexicon limitations are unchanged; new pairs pass the existing source filter.
