"""Opt-in LangGraph controller, deliberately bounded and without autonomous tools.

No prompts, responses, answers, API keys or passages are written into traces.
Graphs are request-local: no shared mutable state; no external tracing is configured here.
"""
from time import perf_counter
from typing import Any, TypedDict
from uuid import uuid4
from model_config import model_for


class PuzzleState(TypedDict, total=False):
    attempt: int
    data: dict | None
    puzzle: Any
    candidates: list
    accepted: bool
    review: dict | None
    result: dict
    results: list
    trace: list[dict]


class WorkflowError(RuntimeError):
    def __init__(self, message, trace):
        super().__init__(message)
        self.trace = trace


class WorkflowExhausted(WorkflowError):
    """All candidates were rejected within the configured attempt budget."""


def _graph_api():
    try:
        from langgraph.graph import StateGraph, START, END
    except ImportError as exc:
        raise RuntimeError("Agentic mode needs LangGraph. Install requirements.txt or select classic mode.") from exc
    return StateGraph, START, END


def _event(state, node, outcome, reason, started, model=None, attempt=None):
    item = dict(node=node, outcome=outcome, reason=reason,
                attempt=state.get("attempt", 0) if attempt is None else attempt,
                duration_ms=round((perf_counter() - started)*1000, 1))
    if model:
        item["model"] = model
    return [*state.get("trace", []), item]


def _audit(trace, path):
    return dict(run_id=uuid4().hex, workflow="agentic", path=path,
                generation_attempts=None if path == "source_grounded" else sum(e["node"] == "generate" for e in trace),
                review_attempts=None if path == "source_grounded" else sum(e["node"] == "review" and e.get("model") is not None for e in trace),
                events=trace)


def run_puzzle(service):
    """Generate → local validate → context review → accept; rejections loop within budget."""
    StateGraph, START, END = _graph_api()
    budget = service.request["attempts"]

    def generate(state):
        started = perf_counter()
        attempt = state.get("attempt", 0) + 1
        # Do not retry provider errors (auth, billing, rate limits, etc.) silently.
        try:
            events = state.get("trace", [])
            feedback = events[-1]["reason"] if events and events[-1]["outcome"] == "rejected" else ""
            data = service.generate(feedback=feedback)
        except Exception as exc:
            trace = _event(state, "generate", "error", type(exc).__name__, started,
                           model_for("generation"), attempt)
            raise WorkflowError("AI generation request failed. Check the API configuration and service status.", trace) from exc
        return dict(attempt=attempt, data=data, puzzle=None, candidates=[], accepted=False, review=None,
                    trace=_event(state, "generate", "ok" if data is not None else "rejected",
                                 "Candidate proposed" if data is not None else "Malformed response",
                                 started, model_for("generation"), attempt))

    def validate(state):
        started = perf_counter()
        puzzle, candidates, reason = service.validate(state.get("data"))
        return dict(puzzle=puzzle, candidates=candidates,
                    trace=_event(state,"local_validation","ok" if candidates else "rejected",reason,started))

    def review(state):
        started = perf_counter()
        themed = bool(service.request["theme"])
        try:
            verdict = service.review(state["puzzle"]) if themed else None
        except Exception as exc:
            trace = _event(state, "review", "error", type(exc).__name__, started, model_for("verification"))
            raise WorkflowError("AI context review failed. No unreviewed themed puzzle was accepted.", trace) from exc
        accepted = not themed or verdict is not None
        return dict(review=verdict, accepted=accepted,
                    trace=_event(state,"review","ok" if themed and accepted else ("skipped" if not themed else "rejected"),
                                 "Context review passed" if themed and accepted else ("No theme requested" if not themed else "Context review declined"),
                                 started,model_for("verification") if themed else None))

    def finish(state):
        started = perf_counter()
        result = service.finalize(state["data"], state["puzzle"], state["candidates"], state.get("review"))
        trace = _event(state,"publish","ok","Locally validated puzzle returned",started)
        result["metadata"]["workflow_trace"] = _audit(trace, "themed" if service.request["theme"] else "unthemed")
        return dict(result=result, trace=trace)

    def retry_or_stop(state):
        return "generate" if state["attempt"] < budget else "stop"

    graph = StateGraph(PuzzleState)
    graph.add_node("generate", generate)
    graph.add_node("local_validation", validate)
    graph.add_node("review", review)
    graph.add_node("publish", finish)
    graph.add_edge(START, "generate")
    graph.add_edge("generate", "local_validation")
    graph.add_conditional_edges("local_validation", lambda s: "review" if s["candidates"] else retry_or_stop(s),
                                {"review":"review","generate":"generate","stop":END})
    graph.add_conditional_edges("review", lambda s: "publish" if s["accepted"] else retry_or_stop(s),
                                {"publish":"publish","generate":"generate","stop":END})
    graph.add_edge("publish", END)
    final = graph.compile().invoke({"attempt":0,"trace":[]}, config={"recursion_limit": budget*4+5})
    if "result" not in final:
        raise WorkflowExhausted(f"No playable puzzle passed validation after {budget} AI attempts.", final["trace"])
    return final["result"]


def run_grounded(grounded_service):
    """A separate route retains existing evidence, inflection and solver checks."""
    StateGraph, START, END = _graph_api()

    def grounded(state):
        started = perf_counter()
        try:
            results = grounded_service()
        except Exception as exc:
            trace = _event(state,"source_grounded","error",type(exc).__name__,started)
            if isinstance(exc, ValueError) and str(exc).startswith("Source Grounded supports"):
                raise WorkflowError(str(exc), trace) from exc
            raise WorkflowError("Source-grounded generation failed. Check the source, dependencies and API configuration.", trace) from exc
        trace = _event(state,"source_grounded","ok" if results else "rejected",
                       f"{len(results)} evidence-checked playable puzzles",started)
        # All returned puzzles already passed the existing literary grounding gate.
        audit = _audit(trace, "source_grounded")
        for result in results:
            result["metadata"]["workflow_trace"] = audit
        return dict(results=results,trace=trace)

    graph = StateGraph(PuzzleState)
    graph.add_node("source_grounded", grounded)
    graph.add_edge(START,"source_grounded")
    graph.add_edge("source_grounded",END)
    return graph.compile().invoke({"trace":[]},config={"recursion_limit":4})["results"]
