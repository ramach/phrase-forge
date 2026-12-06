# Sprint 2.5.3b.1 — local validation candidate

Run with Python 3.12: `python -m pip install -r requirements.txt`, then `python -m streamlit run living_prototype.py`. The supplied original source is included; `python fetch_merchant.py` reuses it or tries the mirror and Gutenberg. Keep the original license/header intact. Review Gutenberg trademark/distribution terms before commercial distribution.

Source Grounded puzzles (including Sonnet 18) enforce max(total letters minus two, 6 for vowel initial or 7 otherwise). Existing non-grounded rules unchanged. Canonical grader, solver cache, hint candidates and explanations share this rule. Partial collections are permitted. Merchant generation prefers distinct scenes, then distinct passages; may use repeated scenes/passages if necessary. The bounded retrieval may produce fewer puzzles and diversity can increase generation calls.

Contextual phrase cards are opt-in, cached separately by ordered words, topic, evidence and model. They supplement general cards and do not change role-quiz scoring. AI explanations are not independently verified. The existing embedding cache is local and may be lost on cloud restart.

For staging use a separate Git branch/app, Python 3.12, entrypoint living_prototype.py and OPENAI_API_KEY in Streamlit secrets. Do not commit secrets. Existing Streamlit configuration retained. Live API, actual FAISS integration, full dictionary availability and cloud deployment require local/staging validation. No public deployment performed.

74 offline tests passed in the build environment; wordfreq and live RAG dependencies were unavailable there. Source structure test uses a lightweight Document substitute. 
