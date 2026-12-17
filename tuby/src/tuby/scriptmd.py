from .models import Script


def to_markdown(script: Script) -> str:
    lines = [f"# {script.title}", "", f"**Hook:** {script.hook}", ""]
    for i, scene in enumerate(script.scenes, 1):
        lines += [f"## Scène {i}", "", scene.text, "", "Zoektermen: " + "; ".join(scene.queries), ""]
    lines += ["## Beweringen", ""]
    lines += [f"- {c.claim} — {c.source}" for c in script.claims]
    return "\n".join(lines).rstrip() + "\n"


def from_markdown(text: str, base: Script) -> Script:
    """Lees een (met de hand bewerkt) script.md terug. Velden die niet in de markdown staan,
    zoals beschrijving en tags, komen uit `base`."""
    from .models import Claim, Scene

    title, hook = base.title, base.hook
    scenes: list[Scene] = []
    claims: list[Claim] = []
    section = None
    body: list[str] = []
    queries: list[str] = []

    def flush():
        if section == "scene":
            joined = " ".join(l.strip() for l in body if l.strip())
            if joined:
                scenes.append(Scene(text=joined, queries=queries))

    for line in text.splitlines():
        if line.startswith("## "):
            flush()
            body, queries = [], []
            section = "claims" if line[3:].strip().lower().startswith("bewering") else "scene"
        elif line.startswith("# "):
            title = line[2:].strip()
        elif line.startswith("**Hook:**"):
            hook = line[len("**Hook:**"):].strip()
        elif section == "scene" and line.lower().startswith("zoektermen:"):
            queries = [q.strip() for q in line.split(":", 1)[1].split(";") if q.strip()]
        elif section == "scene":
            body.append(line)
        elif section == "claims" and line.startswith("- "):
            claim, _, source = line[2:].partition(" — ")
            claims.append(Claim(claim=claim.strip(), source=source.strip()))
    flush()
    return base.model_copy(update=dict(title=title, hook=hook, scenes=scenes, claims=claims))
