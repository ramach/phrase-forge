"""Versioned, public-domain scientific excerpts and editorial candidate pairs.

The registry is local, deliberately small, and must be extended by sourcing
actual editions. A theme match never licenses the invention of a quotation.
"""
import json
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from random import SystemRandom

ROOT = Path(__file__).resolve().parent
CORPUS = ROOT / 'data' / 'classical_physics_sources.json'
ALIASES = {'classical physics', 'classical mechanics', 'newtonian mechanics'}
SUPPORTED_THEMES = ('Sonnet 18', 'The Merchant of Venice', 'Classical Physics')


def recognized(theme):
    return ' '.join(theme.lower().split()) in ALIASES


@lru_cache(maxsize=1)
def _registry():
    raw = CORPUS.read_bytes()
    records = json.loads(raw)
    if not isinstance(records, list) or not records:
        raise ValueError('Scientific source registry is empty.')
    ids = set()
    for record in records:
        fields = ('id','title','author','edition','section','url','passage',
                  'discipline','transcription')
        if any(not isinstance(record.get(k),str) or not record[k].strip() for k in fields):
            raise ValueError('Incomplete scientific source record.')
        if record['id'] in ids or not record['url'].startswith('https://en.wikisource.org/wiki/'):
            raise ValueError('Invalid scientific source identifier or reference URL.')
        if not isinstance(record.get('pairs'),list) or not record['pairs']:
            raise ValueError('Missing editorial scientific pairs.')
        ids.add(record['id'])
    return records, sha256(raw).hexdigest()


def retrieve_science(theme, limit=40):
    """A tiny local corpus needs no embeddings, HTTP calls or generative retrieval.

    Rotate across sources for variety, not across unrelated works. Mechanics
    aliases intentionally exclude thermal and wave/optical topics.
    """
    if not recognized(theme):
        raise ValueError('No scientific source library for this theme.')
    from langchain_core.documents import Document
    records, digest = _registry()
    mechanics = ' '.join(theme.lower().split()) != 'classical physics'
    selected = [r for r in records if not mechanics or r['discipline']=='mechanics']
    SystemRandom().shuffle(selected)
    return [
        Document(page_content=r['passage'], metadata=dict(
            title=r['title'], author=r['author'], edition=r['edition'],
            url=r['url'], section=r['section'], transcription=r['transcription'],
            source_kind='scientific', discipline=r['discipline'],
            passage_id='physics:'+r['id'], line=1, line_scope='local_excerpt',
            corpus_sha256=digest,
        )) for r in selected[:limit]
    ]


def editorial_proposals(batch):
    """Return only local editorial proposals, with explicit attestations.

    Evidence is still checked by the same independent token gate; metadata
    cannot be constructed from an AI response.
    """
    records, _ = _registry()
    by_id = {'physics:'+r['id']:r for r in records}
    pairs = []
    for doc in batch:
        pid = doc.metadata['passage_id']
        for p in by_id[pid]['pairs']:
            pairs.append(dict(id=pid, word1=p['word1'], word2=p['word2'],
                              original1=p['word1'], original2=p['word2']))
    return pairs


def editorial_reason(passage_id, word1, word2):
    records, _ = _registry()
    for r in records:
        if 'physics:'+r['id']==passage_id:
            for p in r['pairs']:
                if (p['word1'],p['word2'])==(word1,word2):
                    return p['reason']
    raise ValueError('Scientific pair is not in the source registry.')


def candidates(theme):
    from evidence_verification import verify_candidates
    batch = retrieve_science(theme)
    yield from verify_candidates(editorial_proposals(batch), batch)


def grounded_science(theme, len_a=5, len_b=4, allow_swap=True, min_letters=7,
                     require_english=True, lexicon_profile='standard', count=10):
    """Classic mode: editorial relation + exact tokens + canonical local solver."""
    from literary_grounding import validated_grounded_item
    from retrieval_workflow import choose_items
    if not 1 <= count <= 10:
        raise ValueError('Source-grounded count must be 1–10.')
    items = []
    for a,b,evidence in candidates(theme):
        item = validated_grounded_item(a,b,evidence,min_letters,require_english,lexicon_profile)
        if item:
            items.append(item)
    prefer={(len_a,len_b)}
    if allow_swap:
        prefer.add((len_b,len_a))
    return choose_items(items,count,prefer)
