from types import SimpleNamespace
import hybrid_retrieval as h
import literary_grounding as g

def test_fusion():
    a,b,c=[SimpleNamespace(metadata={'passage_id':x}) for x in 'abc']
    assert h.fuse([[a,b],[c,b]])[0] is b

def test_routing():
    assert g.resolve_mode('The Merchant of Venice - Act IV','Contextually Authentic')==g.MODE
    assert g.resolve_mode('Bank Reform','Contextually Authentic')=='Contextually Authentic'

def test_ingestion(monkeypatch):
    import sys
    monkeypatch.setitem(sys.modules,'langchain_core.documents',SimpleNamespace(Document=SimpleNamespace))
    docs=h.ingest('ACT I\nSCENE I\nFirst passage\n\nSCENE II\nSecond passage',{'title':'fixture'})
    assert [(d.metadata['scene'],d.metadata['line']) for d in docs]==[('I',3),('II',6)]
