import subprocess

from tuby.captions import write_ass
from tuby.models import Scene
from tuby.project import Project
from tuby.voice import Word, audio_duration, find_own_recording, proportional_timings, scene_spans, synthesize
from test_project import make_script


def test_proportional_timings_cover_duration_monotonically():
    words = proportional_timings("One two three four.", 8.0)
    assert [w.text for w in words] == ["One", "two", "three", "four."]
    assert words[0].start == 0 and abs(words[-1].end - 8.0) < 1e-9
    assert all(a.end <= b.start + 1e-9 for a, b in zip(words, words[1:]))


def test_longer_words_get_more_time():
    words = proportional_timings("a extraordinarily", 10.0)
    assert (words[1].end - words[1].start) > (words[0].end - words[0].start)


def test_scene_spans_are_contiguous_and_hook_belongs_to_first_scene():
    script = make_script(hook="Hook here.", scenes=[Scene(text="One two."), Scene(text="Three four five six.")])
    words = proportional_timings(script.narration, 10.0)
    spans = scene_spans(script, words, 10.0)
    assert len(spans) == 2
    assert spans[0][0] == 0 and spans[-1][1] == 10.0 and spans[0][1] == spans[1][0]
    assert abs(spans[0][1] - words[4].start) < 1e-9  # "Hook here. One two." = 4 words


def test_find_own_recording(tmp_path):
    p = Project.create(tmp_path, "x")
    assert find_own_recording(p) is None
    (p.root / "opname.m4a").write_bytes(b"x")
    assert find_own_recording(p).name == "opname.m4a"


class FakeCommunicate:
    def __init__(self, text, voice, boundary):
        assert boundary == "WordBoundary"
        self.text = text

    async def stream(self):
        yield {"type": "audio", "data": b"ab"}
        yield {"type": "WordBoundary", "offset": 1_000_000, "duration": 5_000_000, "text": "Hello"}
        yield {"type": "audio", "data": b"cd"}
        yield {"type": "WordBoundary", "offset": 7_000_000, "duration": 4_000_000, "text": "world"}


def test_synthesize_writes_audio_and_returns_word_times(tmp_path):
    out = tmp_path / "v.mp3"
    words = synthesize("Hello world", out, communicate=FakeCommunicate)
    assert out.read_bytes() == b"abcd"
    assert words == [Word("Hello", 0.1, 0.6), Word("world", 0.7, 1.1)]


def test_audio_duration_reads_real_file(tmp_path):
    f = tmp_path / "a.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=2", str(f)], check=True)
    assert abs(audio_duration(f) - 2.0) < 0.05


def test_ass_captions_group_words(tmp_path):
    words = proportional_timings("One two three four. Five", 5.0)
    out = tmp_path / "c.ass"
    write_ass(words, out, 1080, 1920)
    text = out.read_text()
    assert "PlayResX: 1080" in text
    dialogues = [l for l in text.splitlines() if l.startswith("Dialogue:")]
    assert len(dialogues) == 3  # "One two three" / "four." (sentence end) / "Five"
    assert dialogues[1].endswith("four.")
