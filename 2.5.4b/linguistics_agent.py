"""On-demand linguistics interface. Existing caches and unverified labels are retained.

No enrichment is scheduled while generating a puzzle, and no card grants scoring
authority. This adapter establishes a boundary for a later linguistics subgraph.
"""
from ai_lexical_enrichment import enrich_word
from contextual_word_cards import cached_context, enrich_context


class LinguisticsAgent:
    def word_card(self, word, force=False):
        return enrich_word(word, force=force)

    def cached_phrase(self, word1, word2, topic, evidence=None):
        return cached_context(word1, word2, topic, evidence)

    def phrase_card(self, word1, word2, topic, evidence=None):
        return enrich_context(word1, word2, topic, evidence)
