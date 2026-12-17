import json
import subprocess

from tuby.models import Scene
from tuby.project import Project
from tuby.render import render_project
from tuby.voice import audio_duration, make_voice
from test_project import make_script


def ff(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def probe(path, entries):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", entries,
                          "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    return json.loads(out)["streams"][0]


def build(tmp_path, fmt="short", credits=None):
    p = Project.create(tmp_path, "r")
    p.save_script(make_script(format=fmt, hook="Hook.", scenes=[
        Scene(text="Scene one words here."), Scene(text="Scene two words."), Scene(text="Scene three.")]))
    ff("-f", "lavfi", "-i", "sine=d=3", str(p.root / "opname.wav"))
    ff("-f", "lavfi", "-i", "testsrc=s=1600x900", "-frames:v", "1", str(p.media_dir / "00-1.png"))
    ff("-f", "lavfi", "-i", "testsrc2=s=640x480:d=1", str(p.media_dir / "01-1.mp4"))
    credits = credits if credits is not None else [
        {"scene": 0, "file": "00-1.png", "kind": "image"},
        {"scene": 1, "file": "01-1.mp4", "kind": "video"},
    ]
    p.credits_json.write_text(json.dumps(credits))
    make_voice(p)
    return p


def test_render_short_matches_voice_length_and_size(tmp_path):
    p = build(tmp_path)  # scene 3 has no media: reuses scene 2's clip
    out = render_project(p, preset="ultrafast")
    s = probe(out, "stream=width,height")
    assert (s["width"], s["height"]) == (1080, 1920)
    assert abs(audio_duration(out) - 3.0) < 0.5
    assert p.captions_ass.exists()


def test_render_without_any_media_uses_dark_cards(tmp_path):
    p = build(tmp_path, fmt="doc", credits=[])
    out = render_project(p, preset="ultrafast")
    s = probe(out, "stream=width,height")
    assert (s["width"], s["height"]) == (1920, 1080)


def test_render_with_music(tmp_path):
    p = build(tmp_path)
    music = tmp_path / "m.wav"
    ff("-f", "lavfi", "-i", "sine=f=220:d=1", str(music))  # shorter than voice: must loop
    out = render_project(p, music=music, preset="ultrafast")
    assert abs(audio_duration(out) - 3.0) < 0.5
