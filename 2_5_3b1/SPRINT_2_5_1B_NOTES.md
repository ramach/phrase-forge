# Sprint 2.5.1b — Source-name filtering

- Reject recognized proper names in AI-generated source pairs in Standard Mode, including character-name pairs such as ALICE FORD.
- Apply the same source-pair gate to Discovery Collections, including custom generator output.
- Extend the offline name index with ALICE, FORD, and TULLOCH; preserve ordinary-English senses where explicitly curated (e.g., ford).
- Names & Places mode continues to permit recognized names.
- AI prompt now asks for ordinary vocabulary source pairs, not character or place names.
- Regression tests added; 61 tests passed in the supplied environment.

## Limitations
This is a deterministic known-name filter, not a complete named-entity recognition system. Unlisted proper names can still pass. Thematically authentic source pair verification is planned for Sprint 2.5.2.
