"""Regression and adversarial evidence checks; no live API calls."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

import hybrid_retrieval as h
from evidence_verification import verify_candidate, verify_candidates, review_playable
from retrieval_index import EmbeddingCache, cache_key, checked_vector
from agentic_workflow import WorkflowError, WorkflowExhausted
from game_backend import grade_solution
from literary_grounding import validated_grounded_item
from ai_theme_collections import create_collection


def doc(text, line=10, act='I',scene='I'):
    from langchain_core.documents import Document
    return Document(page_content=text,metadata=dict(title='The Merchant of Venice',author='William Shakespeare',
                    url='https://www.gutenberg.org/ebooks/1515',line=line,passage_id=str(line),act=act,scene=scene))


def proposal(a,b,line=10,original1=None,original2=None):
    return dict(id=str(line),word1=a,word2=b,original1=original1 or a,original2=original2 or b)


def test_exact_evidence_and_line_hash():
    from hashlib import sha256
    d=doc("SALANIO.\nThe better part of my affections would\nBe with my hopes abroad.")
    a,b,e=verify_candidate(proposal('better','part'),{'10':d})
    assert (a,b)==('better','part')
    assert e['passage']==d.page_content and e['end_line']==12
    assert [m['line'] for m in e['mappings']]==[11,11]
    assert e['evidence_kind']=='adjacent_tokens'
    assert e['passage_sha256']==sha256(d.page_content.encode()).hexdigest()


def test_fabricated_quote_id_and_synonym_rejected():
    d=doc("The better part of my affections would")
    by_id={'10':d}
    for raw in [proposal('young','love'),proposal('better','part',99),
                proposal('superior','part',original1='better'),
                proposal('better','parts',original2='part'),
                {"id":"10","word1":"better","word2":"part"},
                proposal('part','parts',original1='part',original2='part')]:
        assert verify_candidate(raw,by_id) is None


def test_stage_directions_speaker_labels_and_cross_turn():
    d=doc("SALANIO.\n[Enter a better speaker,\n with a part.]\nYour words are well.\nANTONIO.\nThe heart is moved.")
    by_id={'10':d}
    for a,b in [('better','part'),('salanio','words'),('words','heart'),('antonio','heart')]:
        assert verify_candidate(proposal(a,b),by_id) is None
    # Inline stage directions cannot eliminate valid spoken terms.
    d=doc("SALANIO.\n[Aside] The better part of my affections.")
    assert verify_candidate(proposal('better','part'),{'10':d})


def test_adaptation_and_nonverbatim_pair_labeled():
    d=doc("The wind blows; the rough winds shake leaves. My love's desire.")
    e=verify_candidate(proposal('rough','wind',original2='winds'),{'10':d})[2]
    assert e['evidence_kind']=='adapted' and e['mappings'][1]['original']=='winds'
    assert verify_candidate(proposal('love','desire',original1="love's"),{'10':d})[2]['evidence_kind']=='adapted'
    assert verify_candidate(proposal('wind','leaves'),{'10':d})[2]['evidence_kind']=='paired_in_passage'
    pairs=list(verify_candidates([proposal('rough','winds')]*30,[d]))
    assert len(pairs)==1


def test_supplied_source_line_and_checksum():
    from hashlib import sha256
    docs=h.merchant_documents()
    source=h.ROOT/'data'/'merchant_of_venice.txt'
    lines=source.read_text(encoding='utf-8-sig').splitlines()
    selected=next(d for d in docs if d.metadata['line']==352)
    e=verify_candidate(proposal('better','part',352),{'352':selected})[2]
    for mapping in e['mappings']:
        assert mapping['original'] in h.words(lines[mapping['line']-1])
    assert e['source_sha256']==sha256(source.read_bytes()).hexdigest()


def test_act_scene_scope_fails_closed_and_extracts_query():
    docs=h.merchant_documents()
    selected,q=h.merchant_scope('The Merchant of Venice - Act IV Scene 1 - mercy',docs)
    assert selected and q=='mercy'
    assert all(d.metadata['act']=='IV' and d.metadata['scene']=='I' for d in selected)
    selected,_=h.merchant_scope('Merchant of Venice Act 2 Scene 3',docs)
    assert selected and all((d.metadata['act'],d.metadata['scene'])==('II','III') for d in selected)
    for theme in ['Merchant of Venice - Act VI','Merchant of Venice - Scene I',
                  'Merchant of Venice - Act V Scene 9','Merchant of Venice - Act I Act II',
                  'Merchant of Venice Act','Merchant of Venice - Act IV Scene']:
        assert h.merchant_theme(theme)
        with pytest.raises(ValueError):
            h.merchant_scope(theme,docs)


def test_embedding_cache_misses_hits_model_changes_corruption(tmp_path):
    class Emb:
        def __init__(self): self.calls=[]
        def embed_documents(self, texts):
            self.calls.append(texts)
            return [[float(len(t)),1.] for t in texts]
    e=Emb()
    c=EmbeddingCache(tmp_path,'test-a',e)
    first=c.documents(['better part','better part','mercy'])
    assert len(first)==3 and e.calls==[['better part','mercy']]
    assert cache_key('test-a','mercy')!=cache_key('test-b','mercy')
    c.documents(['mercy','better part'])
    assert len(e.calls)==1
    c2=EmbeddingCache(tmp_path,'test-b',e)
    c2.documents(['mercy'])
    assert len(e.calls)==2
    p=c.root/(cache_key('test-a','mercy')+'.json')
    p.write_text('{"broken":true}')
    c.documents(['mercy'])
    assert e.calls[-1]==['mercy'] and len(e.calls)==3
    assert json.loads(p.read_text())['key']==p.stem
    assert not any(x.name.startswith('.vector-') for x in c.root.iterdir())
    for bad in [[],[0,0],[[1]],["nan"],[float("inf")]]:
        with pytest.raises(ValueError):
            checked_vector(bad)


def fake_provider(monkeypatch, replies):
    calls,opts=[],[]
    it=iter(replies)
    def create(**kwargs):
        calls.append(kwargs)
        reply=next(it)
        if isinstance(reply,Exception):
            raise reply
        return SimpleNamespace(output_text=json.dumps(reply))
    def initialize(**kwargs):
        opts.append(kwargs)
        return SimpleNamespace(responses=SimpleNamespace(create=create))
    monkeypatch.setitem(sys.modules,'openai',SimpleNamespace(OpenAI=initialize))
    return calls,opts


@pytest.fixture
def merchant(monkeypatch):
    monkeypatch.setenv('PHRASE_FORGE_WORKFLOW','agentic')
    monkeypatch.setenv('OPENAI_API_KEY','test-only')
    data=[d for d in h.merchant_documents() if d.metadata['line'] in {334,343,352}]
    assert len(data)==3
    monkeypatch.setattr(h,'retrieve_merchant',lambda theme,limit=40:data)
    return data


def test_agentic_review_denial_and_missing_verdict(merchant,monkeypatch):
    for reviews in [[{'id':'0','accepted':False,'reason':'Not meaningful'}],
                    [{'id':'99','accepted':True,'reason':'Wrong ID'}],
                    [{'id':'0','accepted':True,'reason':'Accepted'},{'id':'0','accepted':True,'reason':'Duplicate'}]]:
        calls,_=fake_provider(monkeypatch,[{'pairs':[proposal('better','part',352)]},{'reviews':reviews}])
        with pytest.raises(WorkflowExhausted) as exc:
            create_collection('Merchant of Venice - Act I',3)
        assert len(calls)==2
        assert exc.value.trace[-1]['outcome']=='rejected'


def test_agentic_invalid_evidence_never_calls_reviewer(merchant,monkeypatch):
    calls,_=fake_provider(monkeypatch,[{'pairs':[proposal('young','love',352)]}])
    with pytest.raises(WorkflowExhausted) as exc:
        create_collection('Merchant of Venice',3)
    assert len(calls)==1
    assert any(e['node']=='semantic_review' and e['outcome']=='skipped' for e in exc.value.trace)


def test_agentic_valid_text_impossible_answer_no_review(monkeypatch):
    monkeypatch.setenv('PHRASE_FORGE_WORKFLOW','agentic')
    d=doc('A dark roast was offered.')
    monkeypatch.setattr(h,'retrieve_merchant',lambda theme,limit=40:[d])
    import literary_grounding
    monkeypatch.setattr(literary_grounding,'build_validated_hint_candidates',lambda *a,**k:[])
    calls,_=fake_provider(monkeypatch,[{'pairs':[proposal('dark','roast')]}])
    with pytest.raises(WorkflowExhausted):
        create_collection('Merchant of Venice',3)
    assert len(calls)==1


def test_provider_failure_does_not_publish(merchant,monkeypatch):
    calls,opts=fake_provider(monkeypatch,[{'pairs':[proposal('better','part',352)]},RuntimeError('private error')])
    with pytest.raises(WorkflowError) as exc:
        create_collection('Merchant of Venice',3)
    assert len(calls)==2 and opts==[{'max_retries':0,'timeout':60.0}]
    assert 'private error' not in str(exc.value)
    assert exc.value.trace[-1]['node']=='semantic_review'


def test_batch_cap_without_review(monkeypatch):
    monkeypatch.setenv('PHRASE_FORGE_WORKFLOW','agentic')
    monkeypatch.setattr(h,'retrieve_merchant',lambda theme,limit=40:[doc('No evidence.',10+i) for i in range(45)])
    calls,_=fake_provider(monkeypatch,[{'pairs':[]}]*8)
    with pytest.raises(WorkflowExhausted) as exc:
        create_collection('Merchant of Venice',3)
    assert len(calls)==8
    assert sum(e['node']=='propose_pairs' for e in exc.value.trace)==8


def test_classic_source_exact_gate_no_second_review(merchant,monkeypatch):
    monkeypatch.setenv('PHRASE_FORGE_WORKFLOW','classic')
    calls,_=fake_provider(monkeypatch,[{'pairs':[proposal('better','part',352),proposal('young','love',352)]}])
    items=create_collection('Merchant of Venice',3)
    assert len(items)==1 and len(calls)==1
    assert items[0]['metadata']['context_review']['method']=='hybrid_retrieval_and_exact_text'


def test_agentic_success_trace_and_local_solution(merchant,monkeypatch):
    monkeypatch.setenv('PHRASE_FORGE_VERIFIER_MODEL','test-reviewer')
    calls,_=fake_provider(monkeypatch,[{'pairs':[proposal('better','part',352),proposal('young','love',352)]},
                      {'reviews':[{'id':'0','accepted':True,'reason':'Refers to his affections.'}]}])
    from ai_puzzle_generator import generate_grounded_batch
    results=generate_grounded_batch('Merchant of Venice - Act I',count=3)
    assert len(results)==1 and calls[-1]['model']=='test-reviewer'
    result=results[0]
    assert all(grade_solution(result['puzzle'],x['solution'],7)['ok'] for x in result['validated_candidates'])
    assert result['metadata']['literary_evidence']['ai_relation']=='Refers to his affections.'
    trace=result['metadata']['workflow_trace']
    assert trace['generation_attempts']==trace['review_attempts']==1
    assert [e['node'] for e in trace['events']]==['retrieve','propose_pairs','exact_evidence','local_validation','semantic_review','accumulate','publish']
    assert 'affections' not in json.dumps(trace).lower() and 'barrette' not in json.dumps(trace).lower()


def test_source_ui_partial_collection(monkeypatch,tmp_path,merchant):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv('PHRASE_FORGE_LEXICAL_DB',str(tmp_path/'lexical.sqlite3'))
    calls,_=fake_provider(monkeypatch,[{'pairs':[proposal('better','part',352)]},
                  {'reviews':[{'id':'0','accepted':True,'reason':'Refers to his affections.'}]}])
    app=AppTest.from_file(Path(__file__).resolve().parents[1]/'living_prototype.py',default_timeout=30).run()
    next(x for x in app.text_input if x.label=='Theme').set_value('Merchant of Venice - Act I')
    next(b for b in app.button if b.label=='✨ Create Collection').click().run()
    assert not app.exception and app.session_state['page']=='play' and len(calls)==2
    assert app.session_state['puzzle_words'][:2]==('better','part')
    assert any('Partial collection' in x.value for x in app.caption)
    assert any('AI-reviewed contextual relationship' in x.value for x in app.caption)
    assert any('Literary connection' in x.label for x in app.expander)
    app.run()
    assert not app.exception and len(calls)==2
