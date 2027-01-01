import literary_grounding as g
import pytest

def test_evidence_and_adaptations():
    pairs=list(g.evidence_candidates())
    assert ('rough','wind') in [(a,b) for a,b,e in pairs]
    assert all(m['original'] in g.tokens(e['passage']) for a,b,e in pairs for m in e['mappings'])
    assert not any(w in ('young','youth','love') for a,b,e in pairs for w in (a,b))

def test_mode_and_unsupported():
    assert g.resolve_mode('Sonnet 18','Contextually Authentic') == g.MODE
    assert g.resolve_mode('Sonnet 18','Thematically Inspired') != g.MODE
    with pytest.raises(ValueError): g.grounded_puzzles('Sonnet 19')

def test_no_unplayable_fallback(monkeypatch):
    monkeypatch.setattr(g,'build_validated_hint_candidates',lambda *a,**k: [])
    assert g.grounded_puzzles('Sonnet 18') == []

def test_collection_integration(monkeypatch):
    from ai_theme_collections import create_collection
    monkeypatch.setattr(g,'build_validated_hint_candidates',lambda *a,**k: [{'solution':'mock'}])
    monkeypatch.setattr(g,'compute_difficulty',lambda *a,**k: {})
    items=create_collection('Sonnet 18',3)
    assert len(items)==3
    assert all(i['metadata']['context_review']['source_grounded'] for i in items)
    assert len({tuple(sorted((i['word1'],i['word2']))) for i in items})==3
