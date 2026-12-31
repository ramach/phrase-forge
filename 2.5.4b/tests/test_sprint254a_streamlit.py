"""Headless Streamlit tests: UI remains playable, graph does not run on reruns."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace

from streamlit.testing.v1 import AppTest


def button(app, label):
    return next(b for b in app.button if b.label == label)


def test_living_prototype_agentic_single(monkeypatch, tmp_path):
    monkeypatch.setenv("PHRASE_FORGE_WORKFLOW","agentic")
    monkeypatch.setenv("PHRASE_FORGE_LEXICAL_DB",str(tmp_path/"lexical.sqlite3"))
    monkeypatch.setenv("OPENAI_API_KEY","offline-test")
    for var in ("PHRASE_FORGE_OPENAI_MODEL","PHRASE_FORGE_VERIFIER_MODEL","PHRASE_FORGE_LINGUISTICS_MODEL"):
        monkeypatch.delenv(var,raising=False)
    calls=[]
    def create(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(output_text=json.dumps({"word1":"rain","word2":"delay"}))
    monkeypatch.setitem(sys.modules,"openai",SimpleNamespace(OpenAI=lambda **kwargs: SimpleNamespace(responses=SimpleNamespace(create=create))))
    app=AppTest.from_file(Path(__file__).resolve().parents[1] / "living_prototype.py",default_timeout=30).run()
    assert not app.exception and not calls
    button(app,"Generate Puzzle").click().run()
    assert not app.exception and len(calls)==1
    assert app.session_state["puzzle_words"][:2]==("rain","delay")
    assert app.session_state["last_ai_workflow"]["path"]=="unthemed"
    app.run()
    assert not app.exception and len(calls)==1
    assert any("Last AI workflow"==x.label for x in app.expander)
    # Existing local answer grading remains operational.
    next(x for x in app.text_input if x.label=="Your discovery").set_value("already")
    button(app,"Forge →").click().run()
    assert not app.exception and app.session_state["page"]=="discovery"
    assert len(calls)==1
    button(app,"See What You Discovered →").click().run()
    assert not app.exception and app.session_state["page"]=="word"
    assert len(calls)==1


def test_living_prototype_classic_manual(monkeypatch, tmp_path):
    monkeypatch.setenv("PHRASE_FORGE_WORKFLOW","classic")
    monkeypatch.setenv("PHRASE_FORGE_LEXICAL_DB",str(tmp_path/"lexical.sqlite3"))
    monkeypatch.delenv("OPENAI_API_KEY",raising=False)
    app=AppTest.from_file(Path(__file__).resolve().parents[1] / "living_prototype.py",default_timeout=30).run()
    assert not app.exception
    next(x for x in app.text_input if x.label=="First source word").set_value("blind")
    next(x for x in app.text_input if x.label=="Second source word").set_value("rage")
    button(app,"Play My Puzzle").click().run()
    assert not app.exception and app.session_state["puzzle_words"][:2]==("blind","rage")
    next(x for x in app.text_input if x.label=="Your discovery").set_value("abridge")
    button(app,"Forge →").click().run()
    assert not app.exception and app.session_state["page"]=="discovery"
