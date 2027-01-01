"""Central model selection; read environment at call time (no keys or secrets logged)."""
import os

DEFAULT_MODEL = "gpt-6.1-terra"
DEFAULT_EMBEDDING_MODEL = "text-embedding-3-small"


def _setting(name, default):
    return os.getenv(name, "").strip() or default


def model_for(role="generation"):
    base = _setting("PHRASE_FORGE_OPENAI_MODEL", DEFAULT_MODEL)
    if role == "verification":
        return _setting("PHRASE_FORGE_VERIFIER_MODEL", base)
    if role == "linguistics":
        return _setting("PHRASE_FORGE_LINGUISTICS_MODEL", base)
    if role == "embedding":
        return _setting("PHRASE_FORGE_EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL)
    if role == "generation":
        return base
    raise ValueError("Unknown AI model role")


def workflow_mode():
    mode = _setting("PHRASE_FORGE_WORKFLOW", "classic").lower()
    if mode not in {"classic", "agentic"}:
        raise ValueError("PHRASE_FORGE_WORKFLOW must be classic or agentic.")
    return mode
