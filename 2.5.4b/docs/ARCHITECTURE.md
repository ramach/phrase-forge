# Architecture

```text
Streamlit UI (app.py)
   |
   +-- game_backend.py
   |     +-- phrase bank (data/phrases.json)
   |     +-- grammar engine
   |     +-- canonical grader
   |     +-- Phrase Forge Lexicon (lexicon/)
   |     +-- indexed solver (solver/)
   |
   +-- leaderboard_db.py
   |     +-- SQLite (local fallback)
   |     +-- PostgreSQL (DATABASE_URL)
   |
   +-- ai_puzzle_generator.py
         +-- optional phrase proposal
         +-- deterministic local validation
```

The canonical grader is the single source of truth. Solver, hints, difficulty and solution reveal reuse the same accepted solution set.

## Sprint 2.5.4a — optional agentic orchestration

See [current release notes and architecture diagram](../SPRINT_2_5_4A_NOTES.md). The Living Prototype uses the same canonical grader; the graph coordinates bounded proposal, local validation and theme review. The literary and linguistic services remain independently callable.

## Sprint 2.5.4b — source retrieval and evidence verification

See [current release notes and architecture diagram](../SPRINT_2_5_4B_NOTES.md). Merchant agentic flow explicitly separates retrieve, propose, exact proof, canonical local validation, AI semantic review and publication. Offline Sonnet and general themes follow their previous paths.
