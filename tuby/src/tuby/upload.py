"""Uploaden naar YouTube (standaard als privé)."""

import json
from pathlib import Path

from . import TubyError
from .models import Script
from .project import Project

CONFIG_DIR = Path.home() / ".config" / "tuby"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
LIMIT = 5000


def build_description(script: Script, credits: list[dict]) -> str:
    head = script.description.strip()
    sources = sorted({c.source for c in script.claims if c.source})
    if sources:
        head += "\n\nSources: " + "; ".join(sources)
    lines, seen = [], set()
    for c in credits:
        if c["page_url"] in seen:
            continue
        seen.add(c["page_url"])
        who = f" by {c['creator']}" if c.get("creator") else ""
        lines.append(f"• {c['title'][:80]}{who} ({c['license']}, {c['source']}): {c['page_url']}")
    text = head + "\n\nArchive footage and images:\n"
    for i, line in enumerate(lines):
        if len(text) + len(line) + 60 > LIMIT:
            text += f"…and {len(lines) - i} more (all public domain or openly licensed).\n"
            break
        text += line + "\n"
    return text.strip()


def _credentials():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    secret, token = CONFIG_DIR / "client_secret.json", CONFIG_DIR / "token.json"
    if not secret.exists():
        raise TubyError(f"YouTube is nog niet ingesteld: zet je OAuth-bestand als {secret} (zie README).")
    creds = Credentials.from_authorized_user_file(str(token), SCOPES) if token.exists() else None
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    elif not creds or not creds.valid:
        creds = InstalledAppFlow.from_client_secrets_file(str(secret), SCOPES).run_local_server(port=0)
    token.write_text(creds.to_json())
    token.chmod(0o600)
    return creds


def upload_video(p: Project, privacy: str = "private") -> str:
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    if not p.output_mp4.exists():
        raise TubyError("Er is nog geen video. Draai eerst `tuby render`.")
    script = p.load_script()
    credits = json.loads(p.credits_json.read_text(encoding="utf-8")) if p.credits_json.exists() else []
    tags = list(dict.fromkeys([*script.tags, "history", "micro-history"]))[:15]
    body = {
        "snippet": {"title": script.title[:100], "description": build_description(script, credits),
                    "tags": tags, "categoryId": "27", "defaultLanguage": script.language},
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False,
                   "containsSyntheticMedia": False},
    }
    youtube = build("youtube", "v3", credentials=_credentials())
    request = youtube.videos().insert(part="snippet,status", body=body,
                                      media_body=MediaFileUpload(str(p.output_mp4), chunksize=-1, resumable=True))
    response = None
    while response is None:
        _, response = request.next_chunk()
    video_id = response["id"]
    (p.root / "upload.json").write_text(json.dumps({"id": video_id, "privacy": privacy}, indent=2))
    return video_id
