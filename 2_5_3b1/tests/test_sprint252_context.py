import json
from types import SimpleNamespace
from contextual_verifier import verify_context, MODES
import ai_puzzle_generator as gen
import sys

class Client:
    def __init__(self, replies):
        self.replies = iter(replies)
        self.calls = []
        self.responses = self
    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(output_text=json.dumps(next(self.replies)))

def test_reject_and_malformed_review():
    for reply in [{'accepted':False,'reason':'Anachronism'}, {'accepted':'true','reason':'bad'}, {'accepted':True,'reason':''}]:
        assert verify_context(Client([reply]), 'Merchant of Venice','pound','note') is None

def test_review_metadata():
    result = verify_context(Client([{'accepted':True,'reason':'Legal conflict'}]), 'Merchant of Venice','legal','bond', MODES[1])
    assert result['mode'] == MODES[1] and result['source_grounded'] is False

def test_retry_after_context_rejection(monkeypatch):
    client = Client([{'word1':'pound','word2':'note'}, {'accepted':False,'reason':'Anachronism'}, {'word1':'legal','word2':'bond'}, {'accepted':True,'reason':'Bond is central to the plot'}])
    monkeypatch.setenv('OPENAI_API_KEY','test')
    monkeypatch.setitem(sys.modules,'openai',SimpleNamespace(OpenAI=lambda:client))
    monkeypatch.setattr(gen,'build_validated_hint_candidates',lambda *a,**k:['mock'])
    monkeypatch.setattr(gen,'compute_difficulty',lambda *a,**k:'mock')
    import hybrid_retrieval
    monkeypatch.setattr(hybrid_retrieval, 'merchant_theme', lambda theme: False)
    result = gen.generate_validated_ai_puzzle(theme='Merchant of Venice',attempts=2)
    assert result['puzzle'].word1.lower() == 'legal'
    assert len(client.calls)==4
    assert 'context_review' in result['metadata']
