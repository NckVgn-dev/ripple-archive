"""Ondertitels in beeld (ASS-formaat, wordt door ffmpeg in de video gebrand)."""

from pathlib import Path

MAX_WORDS = 3


def _ts(t: float) -> str:
    cs = int(round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def _groups(words):
    group = []
    for w in words:
        group.append(w)
        if len(group) == MAX_WORDS or w.text.rstrip("\"'”’)").endswith((".", "!", "?", ":", ";")):
            yield group
            group = []
    if group:
        yield group


def write_ass(words, out: Path, width: int, height: int) -> None:
    size = round(width * 0.075)
    margin = round(height * (0.22 if height > width else 0.08))
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,{size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,{max(3, size // 12)},2,2,60,60,{margin},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    for g in _groups(words):
        text = " ".join(w.text for w in g).replace("{", "(").replace("}", ")")
        lines.append(f"Dialogue: 0,{_ts(g[0].start)},{_ts(g[-1].end)},Default,,0,0,0,,{text}")
    out.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")
