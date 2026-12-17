"""Library of Congress: alleen foto's met 'No known restrictions on publication'."""

import httpx

from ..models import Candidate

API = "https://www.loc.gov/photos/"


def _rights(item: dict) -> str:
    adv = item.get("rights_advisory") or (item.get("item") or {}).get("rights_advisory") or []
    return " ".join(adv) if isinstance(adv, list) else str(adv)


def search(query: str, client: httpx.Client, limit: int = 8) -> list[Candidate]:
    r = client.get(API, params={"q": query, "fo": "json", "c": limit})
    r.raise_for_status()
    out = []
    for item in r.json().get("results", []):
        images = ["https:" + u if u.startswith("//") else u for u in item.get("image_url") or []]
        if not images or "no known restrictions" not in _rights(item).lower():
            continue
        contrib = item.get("contributor") or []
        out.append(Candidate(
            id=f"loc:{item['id']}", source="Library of Congress", kind="image",
            title=item.get("title", ""), preview_url=images[0], media_url=images[-1],
            page_url=item["id"], license="Public domain",
            creator=", ".join(contrib) if isinstance(contrib, list) else str(contrib),
        ))
    return out
