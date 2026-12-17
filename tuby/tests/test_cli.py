import json

from typer.testing import CliRunner

from tuby import cli
from tuby.upload import build_description
from test_project import make_script

runner = CliRunner()


def test_description_lists_every_credit_once():
    credits = [
        {"title": "Probe", "creator": "NASA", "license": "Public domain", "source": "Wikimedia Commons", "page_url": "u1"},
        {"title": "Film", "creator": "", "license": "Public domain", "source": "Internet Archive", "page_url": "u2"},
        {"title": "Probe", "creator": "NASA", "license": "Public domain", "source": "Wikimedia Commons", "page_url": "u1"},
    ]
    d = build_description(make_script(description="A tiny unit error."), credits)
    assert d.startswith("A tiny unit error.")
    assert d.count("u1") == 1 and "u2" in d and "Public domain" in d
    assert "NASA MCO report" in d  # bronnen van de beweringen


def test_description_stays_under_youtube_limit():
    credits = [{"title": "x" * 200, "creator": "c", "license": "CC0", "source": "s", "page_url": f"u{i}"} for i in range(100)]
    assert len(build_description(make_script(), credits)) <= 5000


def test_help_lists_all_commands():
    out = runner.invoke(cli.app, ["--help"]).output
    for cmd in ["nieuw", "zoek", "kies", "stem", "render", "upload", "alles"]:
        assert cmd in out


def test_nieuw_creates_project_with_script(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "write_script", lambda topic, fmt, language: make_script(format=fmt))
    res = runner.invoke(cli.app, ["nieuw", "Mars Climate Orbiter", "--formaat", "doc"])
    assert res.exit_code == 0, res.output
    data = json.loads((tmp_path / "projects" / "mars-climate-orbiter" / "script.json").read_text())
    assert data["format"] == "doc"


def test_commands_default_to_latest_project(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "projects" / "old").mkdir(parents=True)
    (tmp_path / "projects" / "new").mkdir()
    import os, time
    os.utime(tmp_path / "projects" / "old", (time.time() - 100, time.time() - 100))
    assert cli.find_project(None).root.name == "new"


def test_error_is_shown_in_dutch_without_traceback(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    res = runner.invoke(cli.app, ["zoek"])
    assert res.exit_code == 1
    assert "tuby nieuw" in res.output and "Traceback" not in res.output


def test_alles_door_runs_every_step_in_order(tmp_path, monkeypatch):
    import tuby.download, tuby.render, tuby.search, tuby.upload, tuby.voice
    monkeypatch.chdir(tmp_path)
    calls = []
    monkeypatch.setattr(cli, "write_script", lambda topic, fmt, language: make_script())
    monkeypatch.setattr(tuby.search, "search_project", lambda p, log: (calls.append("zoek"), p.candidates_json.write_text('{"0": []}')))
    monkeypatch.setattr(tuby.download, "download_selection", lambda p: calls.append("download") or [])
    monkeypatch.setattr(tuby.voice, "make_voice", lambda p, voice: calls.append(f"stem:{voice}") or (p.voice_audio, []))
    monkeypatch.setattr(tuby.render, "render_project", lambda p, music, log: calls.append("render") or p.output_mp4)
    monkeypatch.setattr(tuby.upload, "upload_video", lambda p, privacy: calls.append(f"upload:{privacy}") or "abc")
    res = runner.invoke(cli.app, ["alles", "Mars", "--door"])
    assert res.exit_code == 0, res.output
    assert calls == ["zoek", "download", "stem:en-US-AndrewMultilingualNeural", "render", "upload:private"]
