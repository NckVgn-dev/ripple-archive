"""De video in elkaar zetten met ffmpeg."""

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import TubyError
from .captions import write_ass
from .project import Project
from .voice import audio_duration, load_timings, scene_spans

FPS = 30
SIZES = {"short": (1080, 1920), "doc": (1920, 1080)}
CARD_COLOR = "0x1d1b17"
EXTRA = 1.12  # beelden iets groter schalen, zodat er ruimte is om langzaam te bewegen


def _ffmpeg(args: list[str], cwd: Path | None = None) -> None:
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", *args], capture_output=True, text=True, cwd=cwd)
    if r.returncode != 0:
        raise TubyError("ffmpeg gaf een fout:\n" + r.stderr.strip()[-1500:])


def _media_per_scene(p: Project, n_scenes: int) -> list[list[tuple[Path, str]]]:
    credits = json.loads(p.credits_json.read_text(encoding="utf-8")) if p.credits_json.exists() else []
    scenes: list[list[tuple[Path, str]]] = [[] for _ in range(n_scenes)]
    for c in credits:
        path = p.media_dir / c["file"]
        if c["scene"] < n_scenes and path.exists():
            scenes[c["scene"]].append((path, c.get("kind", "image")))
    # scène zonder beeld: neem het beeld van de vorige scène (of de volgende, voor de eerste)
    for i in range(n_scenes):
        if not scenes[i] and i > 0:
            scenes[i] = scenes[i - 1][-1:]
    for i in reversed(range(n_scenes - 1)):
        if not scenes[i]:
            scenes[i] = scenes[i + 1][:1]
    return scenes


def _image_segment(src: Path, out: Path, d: float, w: int, h: int, n: int, preset: str) -> None:
    W, H = 2 * w, 2 * h  # op dubbele grootte werken: vloeiender bewegen
    iw, ih = _image_size(src)
    pan_x = iw / ih > w / h  # breder dan het beeld: horizontaal pannen, anders verticaal
    move = f"t/{d:.3f}" if n % 2 == 0 else f"1-t/{d:.3f}"
    x = f"(iw-{W})*({move})" if pan_x else f"(iw-{W})/2"
    y = f"(ih-{H})/2" if pan_x else f"(ih-{H})*({move})"
    vf = (f"scale={round(W * EXTRA)}:{round(H * EXTRA)}:force_original_aspect_ratio=increase,"
          f"crop={W}:{H}:x='{x}':y='{y}',scale={w}:{h},setsar=1,fps={FPS},format=yuv420p")
    _ffmpeg(["-loop", "1", "-framerate", str(FPS), "-t", f"{d:.3f}", "-i", str(src), "-vf", vf,
             "-an", "-c:v", "libx264", "-preset", preset, "-crf", "18", str(out)])


def _video_segment(src: Path, out: Path, d: float, w: int, h: int, preset: str) -> None:
    try:
        length = audio_duration(src)
    except TubyError:
        length = 0
    start = min(length * 0.1, max(0.0, length - d))  # archieffilms beginnen vaak met een titelkaart
    vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,fps={FPS},format=yuv420p"
    _ffmpeg(["-stream_loop", "-1", "-ss", f"{start:.3f}", "-i", str(src), "-t", f"{d:.3f}", "-vf", vf,
             "-an", "-c:v", "libx264", "-preset", preset, "-crf", "18", str(out)])


def _card_segment(out: Path, d: float, w: int, h: int, preset: str) -> None:
    _ffmpeg(["-f", "lavfi", "-i", f"color=c={CARD_COLOR}:s={w}x{h}:r={FPS}:d={d:.3f}",
             "-vf", "format=yuv420p", "-c:v", "libx264", "-preset", preset, str(out)])


def _image_size(src: Path) -> tuple[int, int]:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height", "-of", "csv=p=0", str(src)], capture_output=True, text=True)
    try:
        w, h = r.stdout.strip().split(",")[:2]
        return int(w), int(h)
    except ValueError:
        raise TubyError(f"Kan beeld {src.name} niet lezen.")


def render_project(p: Project, music: Path | None = None, preset: str = "medium", log=lambda m: None) -> Path:
    if not p.timings_json.exists():
        raise TubyError("Er is nog geen voice-over. Draai eerst `tuby stem`.")
    script = p.load_script()
    w, h = SIZES[script.format]
    audio, words = load_timings(p)
    total = audio_duration(audio)
    spans = scene_spans(script, words, total)
    media = _media_per_scene(p, len(script.scenes))
    write_ass(words, p.captions_ass, w, h)

    work = Path(tempfile.mkdtemp(prefix="tuby-"))
    try:
        segments = []
        for i, ((start, end), items) in enumerate(zip(spans, media)):
            log(f"Scène {i + 1} van {len(spans)}")
            # elke scène eindigt op een framegrens, zodat het geheel even lang blijft als de stem
            frames = round(end * FPS) - round(start * FPS)
            if frames <= 0:
                continue
            parts = items or [(None, "card")]
            per = [frames // len(parts) + (1 if k < frames % len(parts) else 0) for k in range(len(parts))]
            for k, ((src, kind), f) in enumerate(zip(parts, per)):
                if f <= 0:
                    continue
                d = f / FPS
                out = work / f"seg-{i:03d}-{k}.mp4"
                if kind == "card":
                    _card_segment(out, d, w, h, preset)
                elif kind == "video":
                    _video_segment(src, out, d, w, h, preset)
                else:
                    _image_segment(src, out, d, w, h, i + k, preset)
                segments.append(out)
        listing = work / "list.txt"
        listing.write_text("".join(f"file '{s.name}'\n" for s in segments))
        _ffmpeg(["-f", "concat", "-safe", "0", "-i", "list.txt", "-c", "copy", "video.mp4"], cwd=work)
        shutil.copy(p.captions_ass, work / "captions.ass")

        args = ["-i", "video.mp4", "-i", str(audio.resolve())]
        if music:
            args += ["-stream_loop", "-1", "-i", str(Path(music).resolve())]
            afilter = ("[1:a]asplit=2[v1][v2];[2:a]volume=0.25[m];"
                       "[m][v1]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[duck];"
                       "[v2][duck]amix=inputs=2:duration=first:normalize=0[a]")
        else:
            afilter = "[1:a]anull[a]"
        out = p.output_mp4.resolve()
        _ffmpeg([*args, "-filter_complex", f"[0:v]subtitles=captions.ass[v];{afilter}",
                 "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}",
                 "-c:v", "libx264", "-preset", preset, "-crf", "20", "-pix_fmt", "yuv420p",
                 "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)], cwd=work)
        return p.output_mp4
    finally:
        shutil.rmtree(work, ignore_errors=True)
