from types import SimpleNamespace
import sys
from game_backend import make_puzzle, grade_solution, all_valid_solutions, explain_answer_attempt
from contextual_word_cards import context_key, parse_context
import hybrid_retrieval as h


def test_strict_vowel_and_consonant():
    p=make_puzzle('course','justice',grounded=True)
    for word in ('courtesies','justice'):
        assert not grade_solution(p,word,7,False)['ok']
    p=make_puzzle('rain','delay',grounded=True)
    assert grade_solution(p,'already',7,False)['ok']
    p=make_puzzle('rain','delays',grounded=True)
    g=grade_solution(p,'already',7,False)
    assert not g['ok'] and g['min_required']==8
    assert explain_answer_attempt(p,g,7,False)['effective_minimum']==8
    assert all(len(x['solution'])>=8 for x in all_valid_solutions(p,7,False))


def test_actual_source(monkeypatch):
    monkeypatch.setitem(sys.modules,'langchain_core.documents',SimpleNamespace(Document=SimpleNamespace))
    docs=h.merchant_documents()
    assert [len({d.metadata['scene'] for d in docs if d.metadata['act']==a}) for a in ('I','II','III','IV','V')]==[3,9,5,2,1]
    assert all('End of Project Gutenberg Etext' not in d.page_content for d in docs)


def test_context_cache_identity():
    assert context_key('phase','gate','physics')!=context_key('phase','gate','construction')
    assert context_key('phase','gate','physics')!=context_key('phase','gate','physics',{'line':1})
    card=parse_context(dict(structure='compound noun',role1='noun adjunct',role2='head noun',meaning='Quantum operation',example='A phase gate changes relative phase.',insight='Relative phase affects interference.'))
    assert card['role1']=='noun adjunct'
