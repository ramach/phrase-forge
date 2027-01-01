"""Scientific source-grounding and independent grammar card review.
Actual bundled corpus + local lexicon + LangGraph; mocked model responses."""
import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from ai_puzzle_generator import generate_grounded_batch, generate_validated_ai_puzzle
from ai_theme_collections import create_collection
from game_backend import grade_solution, make_puzzle
from literary_grounding import resolve_mode, MODE, tokens
from science_sources import retrieve_science, editorial_proposals, CORPUS
from evidence_verification import verify_candidates, verify_candidate
from contextual_word_cards import (cached_grammar_review, review_grammar, grammar_review_key,
                                   parse_grammar_review)
from agentic_workflow import WorkflowExhausted


def mock_api(monkeypatch, respond):
    calls=[]
    def create(**kw):
        calls.append(kw)
        return SimpleNamespace(output_text=json.dumps(respond(kw)))
    monkeypatch.setitem(sys.modules,'openai',SimpleNamespace(
        OpenAI=lambda **kw: SimpleNamespace(responses=SimpleNamespace(create=create))))
    return calls


def review_all(kw):
    content=json.loads(kw['input'].split('Return JSON for these items: ',1)[1])
    return {'reviews':[dict(id=x['id'],accepted=True,reason='Supported for offline test.')
                       for x in content['items']]}


def test_science_aliases_and_unknown_themes():
    for name in ('Classical Physics',' classical  mechanics ','Newtonian Mechanics'):
        assert resolve_mode(name,'Contextually Authentic')==MODE
        assert resolve_mode(name,'Thematically Inspired')=='Thematically Inspired'
    assert resolve_mode('Quantum Physics','Contextually Authentic')=='Contextually Authentic'
    with pytest.raises(ValueError,match='No unverified fallback'):
        generate_grounded_batch('Quantum Physics')
    assert resolve_mode('Sonnet 18','Contextually Authentic')==MODE
    assert resolve_mode('Merchant of Venice','Contextually Authentic')==MODE


def test_actual_corpus_exact_provenance_and_known_pair():
    docs=retrieve_science('classical physics')
    assert len(docs)>=10
    digest=hashlib.sha256(CORPUS.read_bytes()).hexdigest()
    by_id={d.metadata['passage_id']:d for d in docs}
    proposals=editorial_proposals(docs)
    exact=list(verify_candidates(proposals,docs))
    assert 10<=len(exact)==len(proposals)<=25
    for a,b,e in exact:
        d=by_id[e['passage_id']]
        assert e['passage']==d.page_content
        assert e['corpus_sha256']==digest
        assert e['passage_sha256']==hashlib.sha256(d.page_content.encode()).hexdigest()
        assert e['source_kind']=='scientific' and e['line_scope']=='local_excerpt'
        assert e['section'] and e['edition'] and e['url'].startswith('https://')
        assert e['editorial_relation'] and all(m['original'] in tokens(e['passage']) for m in e['mappings'])
    p=next((x for x in exact if x[:2]==('deep','water')))
    assert grade_solution(make_puzzle(*p[:2],grounded=True),'repeated',7)['ok']
    assert p[2]['evidence_kind']=='adjacent_tokens'
    p=next((x for x in exact if x[:2]==('equal','time')))
    assert grade_solution(make_puzzle(*p[:2],grounded=True),'emulate',7)['ok']
    assert p[2]['evidence_kind']=='paired_in_passage'


def test_fabricated_or_noneditorial_pair_rejected():
    docs=retrieve_science('Classical Physics')
    by_id={d.metadata['passage_id']:d for d in docs}
    p=next(x for x in editorial_proposals(docs) if x['word1']=='deep')
    for bad in [dict(p,id='bogus'),dict(p,word1='young',original1='young'),
                dict(p,word1='motion',original1='motion'),dict(p,word1='deeper')]:
        assert verify_candidate(bad,by_id) is None


def test_classic_collection_has_ten_unique_playable_and_no_provider(monkeypatch):
    def unexpected(kw):
        raise AssertionError('No provider calls in Classic source mode')
    calls=mock_api(monkeypatch,unexpected)
    items=create_collection('Classical Physics',10)
    assert len(items)==10 and not calls
    assert len({tuple(sorted((r['word1'],r['word2']))) for r in items})==10
    assert len({r['metadata']['literary_evidence']['passage_id'] for r in items})==10
    assert all(r['validated_count']>0 for r in items)
    assert all(r['metadata']['context_review']['method']=='scientific_editorial_pair_and_exact_text' for r in items)
    docs=retrieve_science('Newtonian Mechanics')
    assert docs and all(d.metadata['discipline']=='mechanics' for d in docs)


def test_agentic_science_review_single_call_no_embedding_or_generation(monkeypatch):
    monkeypatch.setenv('PHRASE_FORGE_WORKFLOW','agentic')
    monkeypatch.setenv('PHRASE_FORGE_VERIFIER_MODEL','test-reviewer')
    calls=mock_api(monkeypatch,review_all)
    items=generate_grounded_batch('Classical Physics',count=10)
    assert len(items)==10 and len(calls)==1 and calls[0]['model']=='test-reviewer'
    for item in items:
        assert item['puzzle'].grounded
        assert all(grade_solution(item['puzzle'],s['solution'],7)['ok'] for s in item['validated_candidates'])
        meta=item['metadata']
        assert meta['context_review']['method']=='scientific_editorial_exact_text_and_ai_review'
        assert meta['workflow_trace']['generation_attempts']==0
        assert meta['workflow_trace']['review_attempts']==1
        assert all('model' not in e for e in meta['workflow_trace']['events'] if e['node'] in ('retrieve','propose_pairs'))


def test_agentic_science_rejects_missing_approval(monkeypatch):
    monkeypatch.setenv('PHRASE_FORGE_WORKFLOW','agentic')
    calls=mock_api(monkeypatch,lambda kw:{'reviews':[]})
    with pytest.raises(WorkflowExhausted):
        generate_validated_ai_puzzle(theme='Classical Physics')
    assert len(calls)==1


CARD=dict(structure='Noun phrase',role1='adjective',role2='head noun',
          meaning='Water of substantial depth.',example='Waves travel in deep water.',
          insight='Deep modifies water.')


def test_grammar_review_cached_and_separate(monkeypatch,tmp_path):
    monkeypatch.setenv('PHRASE_FORGE_LEXICAL_DB',str(tmp_path/'cards.db'))
    monkeypatch.setenv('PHRASE_FORGE_VERIFIER_MODEL','test-reviewer')
    e={'source_kind':'scientific','passage':'wave motion on deep water'}
    args=('deep','water','Classical Physics',e,CARD)
    calls=mock_api(monkeypatch,lambda kw:{'approved':True,'reason':'Adjective modifies the head noun.'})
    assert cached_grammar_review(*args) is None
    assert review_grammar(*args)['approved'] is True
    assert len(calls)==1 and calls[0]['model']=='test-reviewer'
    assert cached_grammar_review(*args)['approved']
    assert review_grammar(*args)['approved'] and len(calls)==1
    assert grammar_review_key(*args)!=grammar_review_key(*args[:-1],dict(CARD,role1='noun'))
    assert cached_grammar_review(*args[:-1],dict(CARD,role1='noun')) is None
    assert cached_grammar_review('deep','water','Classical Physics',dict(e,passage='another'),CARD) is None
    monkeypatch.setenv('PHRASE_FORGE_VERIFIER_MODEL','another')
    assert cached_grammar_review(*args) is None


def test_grammar_review_strict_and_negative(monkeypatch,tmp_path):
    monkeypatch.setenv('PHRASE_FORGE_LEXICAL_DB',str(tmp_path/'cards.db'))
    args=('deep','water','Classical Physics',None,CARD)
    for bad in [{}, {'approved':'true','reason':'ok'}, {'approved':True,'reason':''}]:
        with pytest.raises(ValueError):
            parse_grammar_review(bad)
    calls=mock_api(monkeypatch,lambda kw:{'approved':False,'reason':'Needs contextual nuance.'})
    assert review_grammar(*args)['approved'] is False
    assert cached_grammar_review(*args)['approved'] is False and len(calls)==1


def test_scientific_ui_passage_context_and_review(monkeypatch,tmp_path):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv('PHRASE_FORGE_WORKFLOW','agentic')
    monkeypatch.setenv('PHRASE_FORGE_LEXICAL_DB',str(tmp_path/'cards.db'))
    def respond(kw):
        if 'Return JSON for these items:' in kw['input']:
            return review_all(kw)
        if 'Review this contextual grammar card.' in kw['input']:
            return {'approved':True,'reason':'Supported for offline UI test.'}
        return CARD
    calls=mock_api(monkeypatch,respond)
    app=AppTest.from_file(Path(__file__).resolve().parents[1]/'living_prototype.py',default_timeout=45).run()
    assert not calls and not app.exception
    next(x for x in app.text_input if x.label=='Theme').set_value('Classical Physics')
    next(b for b in app.button if b.label=='✨ Create Collection').click().run()
    assert len(calls)==1 and not app.exception
    assert app.session_state['page']=='play'
    assert app.session_state['literary_evidence']['source_kind']=='scientific'
    assert any('Scientific source passage' in x.label for x in app.expander)
    assert any('Historical source excerpt' in x.value for x in app.caption)
    assert not any('Source line 1' in x.value for x in app.caption)
    next(b for b in app.button if b.label=='Identify contextual meaning with AI').click().run()
    assert len(calls)==2 and not app.exception
    next(b for b in app.button if b.label=='Review contextual grammar with AI').click().run()
    assert len(calls)==3 and not app.exception
    assert any('Separate AI grammar review: supported' in x.value for x in app.success)
    app.run()
    assert len(calls)==3 and not app.exception
