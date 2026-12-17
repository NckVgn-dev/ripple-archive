import re
import unicodedata
from pathlib import Path

from .models import Script


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text[:60].strip("-") or "video"


class Project:
    def __init__(self, root: Path):
        self.root = Path(root)

    @classmethod
    def create(cls, base: Path, topic: str) -> "Project":
        slug = slugify(topic)
        root = Path(base) / slug
        n = 2
        while root.exists():
            root = Path(base) / f"{slug}-{n}"
            n += 1
        root.mkdir(parents=True)
        (root / "media").mkdir()
        return cls(root)

    script_json = property(lambda self: self.root / "script.json")
    script_md = property(lambda self: self.root / "script.md")
    candidates_json = property(lambda self: self.root / "candidates.json")
    selection_json = property(lambda self: self.root / "selection.json")
    media_dir = property(lambda self: self.root / "media")
    voice_audio = property(lambda self: self.root / "voice.mp3")
    timings_json = property(lambda self: self.root / "timings.json")
    captions_ass = property(lambda self: self.root / "captions.ass")
    output_mp4 = property(lambda self: self.root / "output.mp4")
    credits_json = property(lambda self: self.root / "credits.json")

    def save_script(self, script: Script) -> None:
        from .scriptmd import to_markdown

        self.script_json.write_text(script.model_dump_json(indent=2), encoding="utf-8")
        self.script_md.write_text(to_markdown(script), encoding="utf-8")

    def load_script(self) -> Script:
        """Laad het script; een script.md dat later bewerkt is dan script.json gaat voor."""
        from .scriptmd import from_markdown

        script = Script.model_validate_json(self.script_json.read_text(encoding="utf-8"))
        if self.script_md.exists() and self.script_md.stat().st_mtime > self.script_json.stat().st_mtime:
            script = from_markdown(self.script_md.read_text(encoding="utf-8"), script)
        return script
