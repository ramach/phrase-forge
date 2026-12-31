"""Real LangGraph runtime, real local lexicon; mocked API only."""
import json
import sys
from types import SimpleNamespace

import pytest

import ai_puzzle_generator as gen
import model_config as cfg
from agentic_workflow import WorkflowError
from ai_theme_collections import create_collection
from contextual_word_cards import context_key
from game_backend import grade_solution
from literary_grounding import tokens

@pytest.fixture
def agentic(monkeypatch):
    monkeypatch.setenv("PHRASE_FORGE_WORKFLOW", "agentic")
    monkeypatch.setenv("OPENAI_API_KEY", "offline-test")
    for var in ("PHRASE_FORGE_OPENAI_MODEL", "PHRASE_FORGE_VERIFIER_MODEL",
                "PHRASE_FORGE_LINGUISTICS_MODEL", "PHRASE_FORGE_EMBEDDING_MODEL"):
        monkeypatch.delenv(var, raising=False)

def fake_api(monkeypatch, replies):
    calls, init = [], []
    replies = iter(replies)
    def create(**kwargs):
        calls.append(kwargs)
        reply = next(replies)
        if isinstance(reply, Exception):
            raise reply
        return SimpleNamespace(output_text=reply if isinstance(reply, str) else json.dumps(reply))
    def client(**kwargs):
        init.append(kwargs)
        return SimpleNamespace(responses=SimpleNamespace(create=create))
    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(OpenAI=client))
    return calls, init

def test_model_configuration_and_cache(monkeypatch, agentic):
    assert cfg.model_for() == "gpt-6.1-terra"
    assert cfg.model_for("embedding") == "text-embedding-3-small"
    monkeypatch.setenv("PHRASE_FORGE_OPENAI_MODEL", "test-default")
    assert cfg.model_for("verification") == "test-default"
    before = context_key("phase","gate","quantum physics")
    monkeypatch.setenv("PHRASE_FORGE_LINGUISTICS_MODEL", "test-linguist")
    assert cfg.model_for("linguistics") == "test-linguist"
    assert context_key("phase","gate","quantum physics") != before
    monkeypatch.setenv("PHRASE_FORGE_VERIFIER_MODEL", "test-reviewer")
    assert cfg.model_for("verification") == "test-reviewer"

def test_workflow_defaults_classic(monkeypatch):
    monkeypatch.delenv("PHRASE_FORGE_WORKFLOW", raising=False)
    assert cfg.workflow_mode() == "classic"
    monkeypatch.setenv("PHRASE_FORGE_WORKFLOW", "typo")
    with pytest.raises(ValueError):
        cfg.workflow_mode()

def test_graph_retries_names_malformed_and_review_rejection(monkeypatch, agentic):
    calls, init = fake_api(monkeypatch, [
        {"word1":"alice","word2":"ford"},
        "not JSON",
        {"word1":"rain","word2":"delay"},
        {"accepted":False,"reason":"Unrelated"},
        {"word1":"rain","word2":"delay","literary_evidence":{"fake":True}},
        {"accepted":True,"reason":"Weather disrupts travel"}
    ])
    monkeypatch.setenv("PHRASE_FORGE_VERIFIER_MODEL","test-reviewer")
    result = gen.generate_validated_ai_puzzle(theme="Travel", attempts=4)
    assert (result["puzzle"].word1,result["puzzle"].word2)==("rain","delay")
    candidates = result["validated_candidates"]
    assert "already" in {x["solution"] for x in candidates}
    assert all(grade_solution(result["puzzle"], x["solution"], 7)["ok"] for x in candidates)
    assert "literary_evidence" not in result["metadata"]
    trace = result["metadata"]["workflow_trace"]
    assert trace["generation_attempts"] == 4 and trace["review_attempts"] == 2
    assert [e["node"] for e in trace["events"]].count("publish") == 1
    assert len(calls)==6 and init==[{"max_retries":0,"timeout":60.0}]
    assert "Source-word policy rejection" in calls[1]["input"]
    assert "Context review declined" in calls[4]["input"]
    assert calls[-1]["model"]=="test-reviewer"
    assert "already" not in json.dumps(trace).lower()
    assert "Weather disrupts" not in json.dumps(trace)

def test_unthemed_skips_context_review(monkeypatch, agentic):
    calls, _ = fake_api(monkeypatch, [{"word1":"rain","word2":"delay"}])
    result = gen.generate_validated_ai_puzzle(attempts=1)
    assert len(calls)==1
    assert result["metadata"]["workflow_trace"]["review_attempts"]==0
    assert "context_review" not in result["metadata"]

def test_graph_no_solution_never_published(monkeypatch, agentic):
    calls, _ = fake_api(monkeypatch, [{"word1":"dark","word2":"roast"}]*2)
    monkeypatch.setattr(gen,"build_validated_hint_candidates",lambda *a,**k:[])
    with pytest.raises(WorkflowError) as exc:
        gen.generate_validated_ai_puzzle(theme="Coffee",attempts=2)
    assert len(calls)==2
    assert all(e["node"]!="publish" for e in exc.value.trace)

def test_graph_provider_failure_stops_collection(monkeypatch, agentic):
    calls, _ = fake_api(monkeypatch,[RuntimeError("private provider text")])
    with pytest.raises(WorkflowError) as err:
        create_collection("Travel",3)
    assert len(calls)==1
    assert "private provider text" not in str(err.value)
    assert err.value.trace[-1]["outcome"]=="error"

def test_graph_no_english_bypass(monkeypatch, agentic):
    with pytest.raises(ValueError,match="English lexicon"):
        gen.generate_validated_ai_puzzle(require_english=False)
    with pytest.raises(ValueError,match="English lexicon"):
        gen.generate_validated_ai_puzzle(theme="Sonnet 18",require_english=False)

def test_sonnet_grounded_collection_real_solver_offline(monkeypatch, agentic):
    monkeypatch.delenv("OPENAI_API_KEY",raising=False)
    calls, _ = fake_api(monkeypatch, [])
    items = create_collection("Sonnet 18",3)
    assert items and len(items)<=3 and not calls
    for item in items:
        evidence=item["metadata"]["literary_evidence"]
        assert all(m["original"] in tokens(evidence["passage"]) for m in evidence["mappings"])
        assert item["validated_count"]>0
        assert item["metadata"]["workflow_trace"]["path"]=="source_grounded"

def test_classic_mode_same_playable_gate(monkeypatch, agentic):
    monkeypatch.setenv("PHRASE_FORGE_WORKFLOW","classic")
    calls, _ = fake_api(monkeypatch,[{"word1":"rain","word2":"delay"}])
    result=gen.generate_validated_ai_puzzle(attempts=1)
    assert "workflow_trace" not in result["metadata"]
    assert "already" in {s["solution"] for s in result["validated_candidates"]}
    assert len(calls)==1

def test_merchant_real_faiss_bm25_and_exact_evidence(monkeypatch, tmp_path, agentic):
    """Actual retrieval/solver libraries, deterministic embeddings and fake proposal API."""
    import hybrid_retrieval as h
    import langchain_openai
    from langchain_core.embeddings import Embeddings
    import faiss  # noqa: F401
    from rank_bm25 import BM25Okapi  # noqa: F401

    selected = [d for d in h.merchant_documents() if d.metadata["line"] in {334,343,352}]
    assert len(selected)==3
    class OfflineEmbeddings(Embeddings):
        def __init__(self, model, **kwargs):
            pass
        def embed_query(self, text):
            words=h.words(text)
            return [float(words.count(k)) for k in ("better","part","venture","ocean")]+[1.0]
        def embed_documents(self,texts):
            return [self.embed_query(t) for t in texts]
    monkeypatch.setattr(langchain_openai, "OpenAIEmbeddings", OfflineEmbeddings)
    monkeypatch.setattr(h, "ROOT", tmp_path)
    monkeypatch.setattr(h,"merchant_documents",lambda:selected)
    h._index.cache_clear()
    calls,_=fake_api(monkeypatch,[{"pairs":[
        {"id":"352","original1":"young","original2":"love","word1":"young","word2":"love"},
        {"id":"352","original1":"better","original2":"part","word1":"better","word2":"part"},
    ]}, {"reviews":[{"id":"0","accepted":True,"reason":"Refers to the greater portion of his affections."}]}])
    try:
        items=create_collection("Merchant of Venice - better part",3)
        assert len(items)==1 and len(calls)==2
        item=items[0]
        assert (item["word1"],item["word2"])==("better","part")
        assert item["metadata"]["literary_evidence"]["line"]==352
        assert item["metadata"]["workflow_trace"]["path"]=="source_grounded"
        assert item["metadata"]["context_review"]["method"]=="hybrid_retrieval_exact_text_and_ai_review"
        assert (tmp_path/"data"/".embedding_cache").exists()
    finally:
        h._index.cache_clear()


def test_linguistics_interface_context_is_on_demand_and_cached(monkeypatch,tmp_path,agentic):
    from linguistics_agent import LinguisticsAgent
    monkeypatch.setenv("PHRASE_FORGE_LEXICAL_DB",str(tmp_path/"lexical.sqlite3"))
    monkeypatch.setenv("PHRASE_FORGE_LINGUISTICS_MODEL","test-linguist")
    card=dict(structure="compound noun",role1="noun adjunct",role2="head noun",
              meaning="Quantum operation",example="A phase gate changes relative phase.",
              insight="Phase can affect interference.")
    calls,_=fake_api(monkeypatch,[card])
    agent=LinguisticsAgent()
    assert agent.cached_phrase("phase","gate","quantum physics") is None
    assert not calls
    assert agent.phrase_card("phase","gate","quantum physics")==card
    assert agent.phrase_card("phase","gate","quantum physics")==card
    assert len(calls)==1 and calls[0]["model"]=="test-linguist"
