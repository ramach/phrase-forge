from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pytest

@pytest.fixture(autouse=True)
def isolate_workflow_configuration(monkeypatch):
    """Existing regression tests exercise Classic unless explicitly opting in.
    Never depend on the developer's live model credentials or tracing settings.
    """
    monkeypatch.setenv("PHRASE_FORGE_WORKFLOW", "classic")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    monkeypatch.setenv("LANGCHAIN_TRACING_V2", "false")
