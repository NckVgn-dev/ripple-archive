from .models import Script


def to_markdown(script: Script) -> str:
    lines = [f"# {script.title}", "", f"**Hook:** {script.hook}", ""]
    for i, scene in enumerate(script.scenes, 1):
        lines += [f"## Scène {i}", "", scene.text, "", "Zoektermen: " + "; ".join(scene.queries), ""]
    lines += ["## Beweringen", ""]
    lines += [f"- {c.claim} — {c.source}" for c in script.claims]
    return "\n".join(lines).rstrip() + "\n"
