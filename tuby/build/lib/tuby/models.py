from typing import Literal

from pydantic import BaseModel, Field


class Claim(BaseModel):
    claim: str
    source: str


class Scene(BaseModel):
    text: str
    queries: list[str] = Field(default_factory=list)


class Script(BaseModel):
    title: str
    hook: str
    scenes: list[Scene]
    claims: list[Claim] = Field(default_factory=list)
    description: str = ""
    tags: list[str] = Field(default_factory=list)
    language: str = "en"
    format: Literal["short", "doc"] = "short"

    @property
    def narration(self) -> str:
        """Alle tekst die voorgelezen wordt: de hook en daarna elke scène."""
        return " ".join([self.hook, *(s.text for s in self.scenes)]).strip()


class Candidate(BaseModel):
    id: str
    source: str
    kind: Literal["image", "video"]
    title: str
    preview_url: str
    media_url: str
    page_url: str
    license: str
    creator: str = ""
