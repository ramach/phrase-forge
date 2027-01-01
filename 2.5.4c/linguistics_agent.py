"""On-demand linguistics interface. Existing caches and unverified labels are retained.

No enrichment or grammar review is scheduled while generating a puzzle, and no card grants scoring authority.
"""
from ai_lexical_enrichment import enrich_word
from contextual_word_cards import cached_context, enrich_context, cached_grammar_review, review_grammar


class LinguisticsAgent:
    def word_card(self, word, force=False):
        return enrich_word(word, force=force)

    def cached_phrase(self, word1, word2, topic, evidence=None):
        return cached_context(word1, word2, topic, evidence)

    def phrase_card(self, word1, word2, topic, evidence=None):
        return enrich_context(word1, word2, topic, evidence)

    def cached_review(self, word1, word2, topic, evidence, card):
        return cached_grammar_review(word1,word2,topic,evidence,card)

    def review_phrase(self, word1, word2, topic, evidence, card):
        return review_grammar(word1,word2,topic,evidence,card)
