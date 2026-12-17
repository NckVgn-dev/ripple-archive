"""Het script schrijven met Claude."""

import anthropic
from pydantic import BaseModel

from . import TubyError
from .models import Claim, Scene, Script

MODEL = "claude-opus-5-5"

SYSTEM = """\
You write scripts for The Ripple Archive, a YouTube channel about micro-history: forgotten
events, small mistakes and little-known decisions that changed the course of history.

The video is illustrated ONLY with real archive material (photographs, newsreels, documents,
maps, newspapers) found in public archives such as Wikimedia Commons, the Internet Archive and
the Library of Congress. No AI images are used. Write with that in mind.

Rules:
- Everything must be true and verifiable. Use only well-documented facts. If a detail is
  disputed or uncertain, leave it out or say so plainly. Never invent quotes, numbers or names.
- List every factual claim the narration makes in `claims`, each with a concrete source
  (a book, an official report, an encyclopedia article, an archive record).
- Open with a hook in one sentence that makes people stay. End on the consequence: the ripple.
- Plain, vivid spoken language. Short sentences. No filler, no "Did you know".
- Split the narration into scenes of 1-3 sentences. Each scene is one shot or a few shots.
- For each scene give 2-4 search queries for archive searches, in English, naming things that
  existed at the time and are likely to have been photographed or filmed: people, places,
  ships, buildings, objects, newspaper headlines, events. Add a year where it helps. Never
  modern stock-footage terms like "dramatic sky" or "person thinking".
- `description`: 2-3 sentences for the YouTube description. `tags`: 5-10 short tags.
"""

LENGTH = {
    "short": "This is a YouTube Short: the narration (hook + all scenes) is 130-160 words, "
    "about 50 seconds when spoken, in 5-8 scenes.",
    "doc": "This is a documentary: the narration (hook + all scenes) is 900-1400 words, "
    "about 6-9 minutes when spoken, in 20-40 scenes.",
}

LANGUAGES = {"en": "English", "nl": "Dutch", "de": "German", "fr": "French", "es": "Spanish"}


class ScriptDraft(BaseModel):
    title: str
    hook: str
    scenes: list[Scene]
    claims: list[Claim]
    description: str
    tags: list[str]


def write_script(topic: str, fmt: str = "short", language: str = "en", client=None) -> Script:
    if fmt not in LENGTH:
        raise TubyError(f"Onbekend formaat '{fmt}': kies 'short' of 'doc'.")
    lang_name = LANGUAGES.get(language, language)
    prompt = (
        f"Topic: {topic}\n\n{LENGTH[fmt]}\n"
        f"Write the title, hook, narration and description in {lang_name}. "
        "Search queries stay in English."
    )
    client = client or anthropic.Anthropic()
    try:
        response = client.beta.messages.parse(
            model=MODEL,
            max_tokens=16000,
            thinking={"type": "adaptive"},
            output_config={"effort": "high"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=SYSTEM,
            messages=[{"role": "user", "content": prompt}],
            output_format=ScriptDraft,
        )
    except anthropic.AuthenticationError as e:
        raise TubyError(
            "Geen toegang tot Claude. Log in met `ant auth login` of zet ANTHROPIC_API_KEY."
        ) from e
    except anthropic.APIConnectionError as e:
        raise TubyError("Kan Claude niet bereiken. Controleer je internetverbinding.") from e
    except anthropic.APIStatusError as e:
        raise TubyError(f"Claude gaf een fout ({e.status_code}): {e.message}") from e

    if response.stop_reason == "refusal":
        raise TubyError("Claude wilde dit onderwerp niet uitwerken. Probeer een ander onderwerp.")
    if response.stop_reason == "max_tokens" or response.parsed_output is None:
        raise TubyError("Het script kwam niet volledig terug. Probeer het opnieuw.")
    draft = response.parsed_output
    return Script(**draft.model_dump(), language=language, format=fmt)
