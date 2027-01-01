"""Shared agentic source retrieval/evidence graph.

Retrieval, proposals, exact proof, solver and semantic review are separate
request-local steps. Rejected or unreviewed pairs cannot reach publication.
"""
from time import perf_counter
from typing import Any, TypedDict

from agentic_workflow import _audit, _event, _graph_api, WorkflowError, WorkflowExhausted
from model_config import model_for


class EvidenceState(TypedDict,total=False):
    passages: list[Any]
    batch: list[Any]
    offset: int
    attempt: int
    raw_pairs: list
    proved: list
    playable: list
    approved: list
    all_approved: list
    results: list
    trace: list[dict]


def choose_items(items, count, preferred_lengths):
    """Unique unordered pairs, then scene/passage diversity, then preferred lengths."""
    ordered = sorted(items,key=lambda item: (len(item['puzzle'].word1),len(item['puzzle'].word2)) not in preferred_lengths)
    unique,seen = [],set()
    for item in ordered:
        p=item['puzzle']; key=tuple(sorted((p.word1,p.word2)))
        if key not in seen:
            seen.add(key)
            unique.append(item)
    chosen=[]; scenes=set(); passages=set()
    # Prefer distinct scenes, then distinct passages, then remaining unique pairs.
    for item in unique:
        e=item['metadata']['literary_evidence']
        scene=(e.get('act'),e.get('scene')) if e.get('source_kind')!='scientific' else (e['title'],e['section'])
        if scene not in scenes:
            chosen.append(item); scenes.add(scene); passages.add(e['passage_id'])
            if len(chosen)>=count:
                return chosen
    for item in unique:
        e=item['metadata']['literary_evidence']
        if e['passage_id'] not in passages:
            chosen.append(item); passages.add(e['passage_id'])
            if len(chosen)>=count:
                return chosen
    for item in unique:
        if item not in chosen:
            chosen.append(item)
            if len(chosen)>=count:
                break
    return chosen


def run_merchant(theme, len_a=5, len_b=4, allow_swap=True, min_letters=7,
                 require_english=True, lexicon_profile='standard', count=10, *, scientific=False):
    if not require_english:
        raise ValueError("Agentic puzzles require English lexicon validation.")
    if not 1 <= count <= 10:
        raise ValueError("Source-grounded count must be 1–10.")
    from hybrid_retrieval import retrieve_merchant, propose_pairs
    from science_sources import retrieve_science, editorial_proposals
    retriever = retrieve_science if scientific else retrieve_merchant
    batch_size = 40 if scientific else 5  # science registry has <25 editorial pairs
    source_label = 'Scientific' if scientific else 'Literary'
    embedding_model = None if scientific else model_for('embedding')
    from evidence_verification import verify_candidates, review_playable
    from literary_grounding import validated_grounded_item
    from openai import OpenAI
    StateGraph,START,END = _graph_api()
    prefer={(len_a,len_b)}
    if allow_swap:
        prefer.add((len_b,len_a))
    # Lazy provider client; no hidden SDK retries inside proposal/review nodes.
    client=None

    def get_client():
        nonlocal client
        if client is None:
            client=OpenAI(max_retries=0, timeout=60.0)
        return client

    def retrieval(state):
        started=perf_counter()
        try:
            passages=retriever(theme, limit=40)[:40]
        except Exception as exc:
            trace=_event(state,'retrieve','error',type(exc).__name__,started,embedding_model)
            message=str(exc) if isinstance(exc,ValueError) and str(exc).startswith((
                'Invalid act number','Invalid scene number','A scene requires',
                'No source passages match','Provide a valid','Install the Merchant source')) else (
                    f'{source_label} retrieval failed. Check the corpus and configuration.' if scientific else
                    'Literary retrieval failed. Check the corpus, embedding configuration and API access.')
            raise WorkflowError(message,trace) from exc
        return dict(passages=passages,offset=0,all_approved=[],
                    trace=_event(state,'retrieve','ok' if passages else 'rejected',
                                 f'{len(passages)} source passages retrieved',started,embedding_model))

    def proposal(state):
        started=perf_counter()
        offset=state['offset']; batch=state['passages'][offset:offset+batch_size]
        attempt=state.get('attempt',0)+1
        try:
            pairs=editorial_proposals(batch) if scientific else propose_pairs(get_client(),batch)
        except Exception as exc:
            trace=_event(state,'propose_pairs','error',type(exc).__name__,started,None if scientific else model_for('generation'),attempt)
            raise WorkflowError(f"{source_label} pair proposal failed; no unverified candidates published.",trace) from exc
        return dict(batch=batch,raw_pairs=pairs,offset=offset+len(batch),attempt=attempt,
                    trace=_event(state,'propose_pairs','ok' if pairs else 'rejected',
                                 f'{len(pairs)} pairs proposed',started,None if scientific else model_for('generation'),attempt))

    def exact_evidence(state):
        started=perf_counter()
        proved=list(verify_candidates(state['raw_pairs'],state['batch']))
        return dict(proved=proved,trace=_event(state,'exact_evidence','ok' if proved else 'rejected',
                    f'{len(proved)} of {len(state["raw_pairs"])} pairs supported by exact source tokens',started))

    def local_gate(state):
        started=perf_counter()
        playable=[]; seen=set()
        approved_keys={tuple(sorted((x['puzzle'].word1,x['puzzle'].word2))) for x in state['all_approved']}
        for a,b,e in state['proved']:
            key=tuple(sorted((a,b)))
            if key in approved_keys or (key,e['passage_id']) in seen:
                continue
            seen.add((key,e['passage_id']))
            item=validated_grounded_item(a,b,e,min_letters,True,lexicon_profile)
            if item is not None:
                playable.append(item)
        return dict(playable=playable,trace=_event(state,'local_validation','ok' if playable else 'rejected',
                    f'{len(playable)} new playable pairs',started))

    def semantic_review(state):
        started=perf_counter()
        playable=state['playable']
        if not playable:
            return dict(approved=[],trace=_event(state,'semantic_review','skipped','No playable pairs',started))
        try:
            approved=review_playable(get_client(),playable,theme)
        except Exception as exc:
            trace=_event(state,'semantic_review','error',type(exc).__name__,started,model_for('verification'))
            raise WorkflowError(f"{source_label} context review failed; no unreviewed pairs published.",trace) from exc
        return dict(approved=approved,trace=_event(state,'semantic_review','ok' if approved else 'rejected',
                    f'{len(approved)} of {len(playable)} playable pairs passed contextual AI review',started,model_for('verification')))

    def accumulate(state):
        started=perf_counter()
        all_approved=state['all_approved']+state['approved']
        results=choose_items(all_approved,count,prefer)
        return dict(all_approved=all_approved,results=results,
                    trace=_event(state,'accumulate','ok' if results else 'rejected',
                                 f'{len(results)} of {count} unique reviewed puzzles ready',started))

    def route(state):
        if len(state.get('results',[]))>=count or state.get('offset',0)>=len(state['passages']) or state.get('attempt',0)>=8:
            return 'publish'
        return 'propose'

    def publish(state):
        started=perf_counter()
        results=state.get('results',[])
        trace=_event(state,'publish','ok' if results else 'rejected',
                     f'{len(results)} of {count} requested puzzles returned',started)
        if not results:
            raise WorkflowExhausted("No playable source-grounded puzzle passed evidence and contextual review.",trace)
        audit=_audit(trace,'source_grounded')
        audit.update(generation_attempts=sum(e['node']=='propose_pairs' and 'model' in e for e in trace),
                     review_attempts=sum(e['node']=='semantic_review' and 'model' in e for e in trace))
        for item in results:
            item['metadata']['workflow_trace']=audit
        return dict(results=results,trace=trace)

    graph=StateGraph(EvidenceState)
    for name,node in [('retrieve',retrieval),('propose',proposal),('exact_evidence',exact_evidence),
                      ('local_validation',local_gate),('semantic_review',semantic_review),
                      ('accumulate',accumulate),('publish',publish)]:
        graph.add_node(name,node)
    graph.add_edge(START,'retrieve')
    graph.add_conditional_edges('retrieve',lambda s:'propose' if s['passages'] else 'publish',
                                {'propose':'propose','publish':'publish'})
    graph.add_edge('propose','exact_evidence')
    graph.add_edge('exact_evidence','local_validation')
    graph.add_edge('local_validation','semantic_review')
    graph.add_edge('semantic_review','accumulate')
    graph.add_conditional_edges('accumulate',route,{'propose':'propose','publish':'publish'})
    graph.add_edge('publish',END)
    final=graph.compile().invoke(dict(trace=[],attempt=0),config={'recursion_limit':8*6+10})
    return final['results']


def run_science(*args, **kwargs):
    """Scientific pilot uses local editorial proposals and one batched AI review."""
    return run_merchant(*args, scientific=True, **kwargs)
