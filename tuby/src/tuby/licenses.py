"""Alleen open licenties: publiek domein, CC0, CC BY en CC BY-SA. Al het andere valt af."""

import re


def normalize(raw: str | None) -> str | None:
    if not raw:
        return None
    s = raw.strip().lower()
    if re.search(r"\b(nc|nd)\b|noncommercial|noderiv|non-commercial", s):
        return None
    if "publicdomain/zero" in s or re.fullmatch(r"cc[ -]?0( 1\.0)?|cc zero", s):
        return "CC0"
    if "publicdomain/mark" in s or s.startswith(("public domain", "pd-", "pd ")) or s in ("pd", "public-domain"):
        return "Public domain"
    m = re.search(r"licenses/(by|by-sa)/(\d\.\d)", s) or re.fullmatch(r"cc[ -](by|by-sa)[ -](\d\.\d)", s)
    if m:
        return f"CC {m.group(1).upper()} {m.group(2)}"
    return None
