"""Session-level AI theme collections; candidate acceptance remains local."""
import re
from ai_puzzle_generator import generate_validated_ai_puzzle, generate_grounded_batch
from lexicon.validators import source_pair_allowed
from contextual_verifier import MODES

DIFFICULTIES = {"Gentle": (4, 4), "Balanced": (5, 4), "Challenge": (6, 5)}

def normalize_theme(theme):
    theme = " ".join(theme.strip().split())
    if not (2 <= len(theme) <= 80) or not re.fullmatch(r"[\w ,&'()\-]+", theme, re.UNICODE):
        raise ValueError("Enter a theme of 2–80 characters using ordinary words and punctuation.")
    return theme

def create_collection(theme, count=3, difficulty="Balanced", generator=None, lexicon_profile="standard", authenticity=MODES[0]):
    theme = normalize_theme(theme)
    from literary_grounding import MODE, resolve_mode
    authenticity = resolve_mode(theme, authenticity)
    if authenticity == MODE:
        if difficulty not in DIFFICULTIES or count not in (3, 5, 10):
            raise ValueError('Invalid collection settings.')
        a,b = DIFFICULTIES[difficulty]
        return [{'word1':r['puzzle'].word1,'word2':r['puzzle'].word2,'phrase':r['puzzle'].phrase_label,'theme':theme,'metadata':r['metadata'],'validated_count':len(r['validated_candidates'])} for r in generate_grounded_batch(theme,a,b,lexicon_profile=lexicon_profile,count=count)]
    if authenticity not in MODES:
        raise ValueError("Unknown authenticity mode")
    if difficulty not in DIFFICULTIES or count not in (3, 5, 10):
        raise ValueError("Invalid collection settings.")
    production = generator is None
    generator = generator or generate_validated_ai_puzzle
    len_a, len_b = DIFFICULTIES[difficulty]
    items, seen = [], set()
    # Bounded retries: do not label a partial collection as complete.
    for _ in range(count * 2):
        if len(items) == count:
            break
        try:
            result = generator(len_a=len_a, len_b=len_b, min_letters=7, theme=theme, attempts=2, lexicon_profile=lexicon_profile, authenticity=authenticity)
        except Exception as exc:
            from model_config import workflow_mode
            if workflow_mode() == "agentic":
                from agentic_workflow import WorkflowExhausted
                if not isinstance(exc, WorkflowExhausted):
                    raise
            continue
        puzzle = result["puzzle"]
        key = (puzzle.word1.lower(), puzzle.word2.lower())
        review = result.get("metadata", {}).get("context_review", {})
        if production and (review.get("mode") != authenticity or review.get("method") != "independent_ai_review"):
            continue
        if tuple(sorted(key)) in seen or not result.get("validated_candidates") or not source_pair_allowed(*key, profile=lexicon_profile):
            continue
        seen.add(tuple(sorted(key)))
        items.append({"word1": puzzle.word1, "word2": puzzle.word2,
                      "phrase": puzzle.phrase_label, "theme": theme,
                      "metadata": result.get("metadata", {}),
                      "validated_count": len(result["validated_candidates"])})
    return items
