from __future__ import annotations

import json
import os
from typing import Any, Dict

from lexicon.validators import source_pair_allowed
from contextual_verifier import verify_context, MODES
from game_backend import (
    build_validated_hint_candidates,
    compute_difficulty,
    make_puzzle,
)


def ai_generation_available() -> bool:
    return bool(os.getenv("OPENAI_API_KEY"))


def _extract_json(text: str) -> Dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    return json.loads(text)


def generate_validated_ai_puzzle(
    len_a: int = 5,
    len_b: int = 4,
    allow_swap: bool = True,
    min_letters: int = 7,
    require_english: bool = True,
    lexicon_profile: str = "standard",
    attempts: int = 5,
    theme: str = "",
    authenticity: str = MODES[0],
) -> Dict[str, Any]:
    """Ask AI for candidates, but trust only Phrase Forge's local validator."""
    from literary_grounding import MODE, resolve_mode, grounded_puzzles
    authenticity = resolve_mode(theme, authenticity)
    if authenticity == MODE:
        results = grounded_puzzles(theme, len_a, len_b, allow_swap, min_letters, require_english, lexicon_profile, count=1)
        if not results:
            raise RuntimeError('No playable source-grounded puzzle found with the current rules.')
        return results[0]
    if authenticity not in MODES:
        raise ValueError("Unknown authenticity mode")
    if not ai_generation_available():
        raise RuntimeError("OPENAI_API_KEY is not configured.")

    from openai import OpenAI

    client = OpenAI()
    theme = theme.strip()[:100]
    lengths = f"{len_a}+{len_b}"
    if allow_swap:
        lengths += f" or {len_b}+{len_a}"

    for _ in range(attempts):
        response = client.responses.create(
            model=os.getenv("PHRASE_FORGE_OPENAI_MODEL", "gpt-5-mini"),
            input=(
                "Return only one JSON object with keys word1, word2, phrase, category, "
                "meaning, example. Propose a recognized natural English two-word phrase. "
                f"Word lengths must be {lengths}. Use alphabetic lowercase words only. "
                "Prefer phrases likely to yield at least one English anagram-like solution using "
                f"at least {min_letters} letters, with a one-letter discount for vowel-starting answers. "
                "Do not include a proposed solution; the application will validate independently. "
                "Both source words must be ordinary vocabulary, never personal names, surnames, "
                "character names, or place names. For literary themes, draw from concepts "
                "and events, not names of characters. "
                + (f"The phrase must have a meaningful, natural connection to this theme: {theme}. " if theme else "")
            ),
        )
        try:
            data = _extract_json(response.output_text)
            a, b = data["word1"], data["word2"]
            if not isinstance(a, str) or not isinstance(b, str):
                continue
            if (len(a), len(b)) not in ({(len_a, len_b), (len_b, len_a)} if allow_swap else {(len_a, len_b)}):
                continue
        except (ValueError, TypeError, KeyError, IndexError):
            continue
        if not source_pair_allowed(data["word1"], data["word2"], lexicon_profile):
            continue
        puzzle = make_puzzle(data["word1"], data["word2"], f"{a} {b}")
        candidates = build_validated_hint_candidates(
            puzzle,
            min_letters_used=min_letters,
            require_english=require_english,
            limit=200,
            lexicon_profile=lexicon_profile,
        )
        if candidates:
            if theme:
                review = verify_context(client, theme, a, b, authenticity, lexicon_profile.endswith("_names"))
                if review is None:
                    continue
                data["context_review"] = review
            data["phrase"] = f"{a} {b}"
            return {
                "puzzle": puzzle,
                "validated_candidates": candidates,
                "difficulty": compute_difficulty(puzzle, min_consonant_len=min_letters, lexicon_profile=lexicon_profile),
                "metadata": data,
            }

    raise RuntimeError(f"No puzzle meeting the requested validation criteria was found after {attempts} AI attempts.")
