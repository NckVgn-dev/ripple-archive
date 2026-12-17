"""Per scène kandidaat-beelden zoeken in alle archieven."""

import json
from typing import Callable

from . import sources as sources_pkg
from .models import Candidate
from .net import http_client
from .project import Project

MAX_PER_SCENE = 16


def search_project(p: Project, sources: dict | None = None, client=None,
                   log: Callable[[str], None] = print) -> dict[int, list[Candidate]]:
    sources = sources if sources is not None else sources_pkg.ALL
    script = p.load_script()
    own_client = client is None
    client = client or http_client()
    failed: set[str] = set()
    result: dict[int, list[Candidate]] = {}
    try:
        for i, scene in enumerate(script.scenes):
            seen: dict[str, Candidate] = {}
            for query in scene.queries:
                for name, src in sources.items():
                    if name in failed:
                        continue
                    try:
                        for c in src.search(query, client):
                            seen.setdefault(c.id, c)
                    except Exception as e:  # een bron die plat ligt mag de rest niet stoppen
                        failed.add(name)
                        log(f"Let op: bron '{name}' werkt niet ({e.__class__.__name__}); ik ga verder zonder.")
            result[i] = list(seen.values())[:MAX_PER_SCENE]
            log(f"Scène {i + 1}: {len(result[i])} beelden gevonden")
    finally:
        if own_client:
            client.close()
    p.candidates_json.write_text(
        json.dumps({str(i): [c.model_dump() for c in cs] for i, cs in result.items()}, indent=2),
        encoding="utf-8")
    return result


def load_candidates(p: Project) -> dict[int, list[Candidate]]:
    raw = json.loads(p.candidates_json.read_text(encoding="utf-8"))
    return {int(k): [Candidate(**c) for c in v] for k, v in raw.items()}


def auto_pick(cands: dict[int, list[Candidate]], prefer_video: bool) -> dict[int, list[str]]:
    picks = {}
    for i, cs in cands.items():
        preferred = [c for c in cs if (c.kind == "video") == prefer_video]
        choice = (preferred or cs)[:1]
        picks[i] = [c.id for c in choice]
    return picks


def load_selection(p: Project) -> dict[int, list[str]]:
    if not p.selection_json.exists():
        return {}
    return {int(k): v for k, v in json.loads(p.selection_json.read_text(encoding="utf-8")).items()}


def save_selection(p: Project, selection: dict) -> None:
    p.selection_json.write_text(json.dumps({str(k): v for k, v in selection.items()}, indent=2), encoding="utf-8")
