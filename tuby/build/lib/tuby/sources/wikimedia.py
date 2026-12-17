"""Wikimedia Commons: foto's, documenten en filmpjes met licentie per bestand."""

import re

import httpx

from ..licenses import normalize
from ..models import Candidate

API = "https://commons.wikimedia.org/w/api.php"


def _text(meta: dict, key: str) -> str:
    return re.sub(r"<[^>]+>", "", meta.get(key, {}).get("value", "")).strip()


def search(query: str, client: httpx.Client, limit: int = 8) -> list[Candidate]:
    r = client.get(API, params={
        "action": "query", "format": "json", "generator": "search", "gsrsearch": query,
        "gsrnamespace": 6, "gsrlimit": limit, "prop": "imageinfo",
        "iiprop": "url|extmetadata|mime", "iiurlwidth": 640,
    })
    r.raise_for_status()
    out = []
    for page in (r.json().get("query") or {}).get("pages", {}).values():
        info = (page.get("imageinfo") or [{}])[0]
        mime = info.get("mime", "")
        kind = "video" if mime.startswith("video/") else "image" if mime.startswith("image/") else None
        meta = info.get("extmetadata", {})
        lic = normalize(_text(meta, "LicenseShortName"))
        if not kind or not lic or not info.get("url"):
            continue
        out.append(Candidate(
            id=f"commons:{page['title']}", source="Wikimedia Commons", kind=kind, title=page["title"],
            preview_url=info.get("thumburl") or info["url"], media_url=info["url"],
            page_url=info.get("descriptionurl", ""), license=lic, creator=_text(meta, "Artist"),
        ))
    return out
