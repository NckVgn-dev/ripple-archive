"""Voice-over: tekst-naar-spraak met edge-tts, of je eigen opname."""

import asyncio
import json
import subprocess
from pathlib import Path
from typing import NamedTuple

from . import TubyError
from .models import Script
from .project import Project

DEFAULT_VOICE = "en-US-AndrewMultilingualNeural"
OWN_RECORDING = ("opname.wav", "opname.mp3", "opname.m4a")
TICKS = 10_000_000  # edge-tts geeft tijden in eenheden van 100 ns


class Word(NamedTuple):
    text: str
    start: float
    end: float


def synthesize(text: str, out: Path, voice: str = DEFAULT_VOICE, communicate=None) -> list[Word]:
    if communicate is None:
        import edge_tts
        communicate = edge_tts.Communicate

    async def run() -> list[Word]:
        words = []
        with open(out, "wb") as fh:
            async for chunk in communicate(text, voice, boundary="WordBoundary").stream():
                if chunk["type"] == "audio":
                    fh.write(chunk["data"])
                elif chunk["type"] == "WordBoundary":
                    start = chunk["offset"] / TICKS
                    words.append(Word(chunk["text"], start, start + chunk["duration"] / TICKS))
        return words

    try:
        return asyncio.run(run())
    except Exception as e:
        raise TubyError(f"De stem maken lukte niet ({e}). Controleer je internetverbinding "
                        "of zet je eigen opname als opname.wav in de projectmap.") from e


def find_own_recording(p: Project) -> Path | None:
    for name in OWN_RECORDING:
        if (p.root / name).exists():
            return p.root / name
    return None


def audio_duration(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    if r.returncode != 0 or not r.stdout.strip():
        raise TubyError(f"Kan de lengte van {path.name} niet lezen.")
    return float(r.stdout.strip())


def proportional_timings(text: str, duration: float) -> list[Word]:
    """Woordtijden schatten als er geen echte zijn (eigen opname): naar woordlengte verdeeld."""
    tokens = text.split()
    weights = [len(t) + 2 for t in tokens]
    total = sum(weights) or 1
    words, t = [], 0.0
    for tok, w in zip(tokens, weights):
        end = t + duration * w / total
        words.append(Word(tok, t, end))
        t = end
    if words:
        words[-1] = words[-1]._replace(end=duration)
    return words


def scene_spans(script: Script, words: list[Word], total: float) -> list[tuple[float, float]]:
    """Begin en eind van elke scène in de voice-over. De hook hoort bij de eerste scène."""
    counts = [len(s.text.split()) for s in script.scenes]
    counts[0] += len(script.hook.split())
    all_words = sum(counts) or 1
    starts, cum = [0.0], 0
    for c in counts[:-1]:
        cum += c
        idx = min(round(cum / all_words * len(words)), len(words) - 1)
        starts.append(words[idx].start if words else total * cum / all_words)
    ends = starts[1:] + [total]
    return list(zip(starts, ends))


def make_voice(p: Project, voice: str = DEFAULT_VOICE) -> tuple[Path, list[Word]]:
    """Maak (of gebruik) de voice-over en bewaar de woordtijden in timings.json."""
    script = p.load_script()
    own = find_own_recording(p)
    if own:
        audio = own
        words = proportional_timings(script.narration, audio_duration(own))
    else:
        audio = p.voice_audio
        words = synthesize(script.narration, audio, voice)
    p.timings_json.write_text(json.dumps({"audio": audio.name, "words": [w._asdict() for w in words]}, indent=2),
                              encoding="utf-8")
    return audio, words


def load_timings(p: Project) -> tuple[Path, list[Word]]:
    data = json.loads(p.timings_json.read_text(encoding="utf-8"))
    return p.root / data["audio"], [Word(**w) for w in data["words"]]
