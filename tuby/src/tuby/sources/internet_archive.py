"""Internet Archive, met o.a. de Prelinger-collectie (publiek domein)."""

import httpx

from ..licenses import normalize
from ..models import Candidate

API = "https://archive.org/advancedsearch.php"
PUBLIC_DOMAIN_COLLECTIONS = {"prelinger", "prelinger_library"}


def search(query: str, client: httpx.Client, limit: int = 8) -> list[Candidate]:
    r = client.get(API, params={
        "q": f"({query}) AND mediatype:(movies OR image)",
        "fl[]": ["identifier", "title", "licenseurl", "collection", "creator", "mediatype"],
        "rows": limit, "output": "json",
    })
    r.raise_for_status()
    out = []
    for doc in r.json().get("response", {}).get("docs", []):
        cols = doc.get("collection") or []
        cols = {cols} if isinstance(cols, str) else set(cols)
        lic = "Public domain" if cols & PUBLIC_DOMAIN_COLLECTIONS else normalize(doc.get("licenseurl"))
        if not lic:
            continue
        ident = doc["identifier"]
        creator = doc.get("creator") or ""
        out.append(Candidate(
            id=f"ia:{ident}", source="Internet Archive",
            kind="video" if doc.get("mediatype") == "movies" else "image",
            title=doc.get("title") or ident, preview_url=f"https://archive.org/services/img/{ident}",
            # het echte bestand wordt pas bij het downloaden opgezocht (zie download.py)
            media_url=f"ia:{ident}", page_url=f"https://archive.org/details/{ident}",
            license=lic, creator=creator if isinstance(creator, str) else ", ".join(creator),
        ))
    return out
