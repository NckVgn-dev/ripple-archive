"""De gekozen beelden downloaden en de bronvermelding vastleggen."""

import hashlib
import json
from pathlib import Path
from urllib.parse import quote, urlparse

from . import TubyError
from .net import http_client
from .project import Project
from .search import load_candidates, load_selection

VIDEO_EXT = (".mp4", ".webm", ".ogv", ".mov", ".mpeg", ".mpg")
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".gif")


def _resolve_ia(identifier: str, kind: str, client) -> str:
    r = client.get(f"https://archive.org/metadata/{identifier}")
    r.raise_for_status()
    files = r.json().get("files", [])
    exts = (".mp4",) if kind == "video" else (".jpg", ".jpeg", ".png")
    usable = [f for f in files if f.get("name", "").lower().endswith(exts)]
    if not usable:
        raise TubyError(f"Geen bruikbaar bestand in Internet Archive-item '{identifier}'.")
    size = lambda f: int(f.get("size") or 0)
    # video: kleinste mp4 (snel te downloaden, ruim genoeg voor een short); foto: grootste
    best = min(usable, key=size) if kind == "video" else max(usable, key=size)
    return f"https://archive.org/download/{identifier}/{quote(best['name'])}"


def _ext(url: str, kind: str) -> str:
    suffix = Path(urlparse(url).path).suffix.lower()
    if suffix in VIDEO_EXT + IMAGE_EXT:
        return suffix
    return ".mp4" if kind == "video" else ".jpg"


def download_selection(p: Project, client=None) -> list[Path]:
    cands = {c.id: (i, c) for i, cs in load_candidates(p).items() for c in cs}
    selection = load_selection(p)
    own = client is None
    client = client or http_client()
    p.media_dir.mkdir(exist_ok=True)
    files, credits = [], []
    try:
        for scene in sorted(selection):
            for n, cid in enumerate(selection[scene], 1):
                if cid not in cands:
                    continue
                c = cands[cid][1]
                url = _resolve_ia(c.media_url[3:], c.kind, client) if c.media_url.startswith("ia:") else c.media_url
                # de id zit in de naam, zodat een gewijzigde keuze nooit een oud bestand hergebruikt
                tag = hashlib.sha1(cid.encode()).hexdigest()[:8]
                path = p.media_dir / f"{scene:02d}-{n}-{tag}{_ext(url, c.kind)}"
                if not path.exists():
                    with client.stream("GET", url) as r:
                        r.raise_for_status()
                        with open(path, "wb") as fh:
                            for chunk in r.iter_bytes():
                                fh.write(chunk)
                files.append(path)
                credits.append(dict(scene=scene, file=path.name, kind=c.kind, title=c.title, source=c.source,
                                    license=c.license, creator=c.creator, page_url=c.page_url))
    finally:
        if own:
            client.close()
    p.credits_json.write_text(json.dumps(credits, indent=2), encoding="utf-8")
    return files
