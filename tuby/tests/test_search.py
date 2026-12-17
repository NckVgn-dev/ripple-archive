import json
import threading
import urllib.request

import httpx
import respx

from tuby.models import Candidate, Scene
from tuby.project import Project
from tuby.search import auto_pick, load_candidates, search_project
from tuby.picker import serve_picker
from tuby.download import download_selection
from test_project import make_script


def cand(i, kind="image", source="S", media_url=None):
    return Candidate(id=f"{source}:{i}", source=source, kind=kind, title=f"t{i}", preview_url="p",
                     media_url=media_url or f"https://media.example/{i}.jpg", page_url=f"https://page/{i}",
                     license="Public domain", creator="c")


class Src:
    def __init__(self, results=None, fail=False):
        self.results, self.fail, self.queries = results or [], fail, []

    def search(self, query, client, limit=8):
        self.queries.append(query)
        if self.fail:
            raise httpx.ConnectError("down")
        return self.results


def project_with_scenes(tmp_path, n=2):
    p = Project.create(tmp_path, "t")
    p.save_script(make_script(scenes=[Scene(text=f"s{i}", queries=[f"q{i}"]) for i in range(n)]))
    return p


def test_failing_source_is_skipped_with_warning(tmp_path):
    p = project_with_scenes(tmp_path)
    warnings = []
    res = search_project(p, {"good": Src([cand(1)]), "bad": Src(fail=True)}, log=warnings.append)
    assert [c.id for c in res[0]] == ["S:1"]
    assert any("bad" in w for w in warnings)
    assert load_candidates(p)[1][0].id == "S:1"


def test_duplicates_across_queries_are_merged(tmp_path):
    p = Project.create(tmp_path, "t")
    p.save_script(make_script(scenes=[Scene(text="s", queries=["a", "b"])]))
    src = Src([cand(1), cand(2)])
    res = search_project(p, {"s": src}, log=lambda m: None)
    assert [c.id for c in res[0]] == ["S:1", "S:2"] and src.queries == ["a", "b"]


def test_auto_pick_prefers_video_for_shorts():
    cands = {0: [cand(1), cand(2, kind="video")], 1: [cand(3)], 2: []}
    assert auto_pick(cands, prefer_video=True) == {0: ["S:2"], 1: ["S:3"], 2: []}
    assert auto_pick(cands, prefer_video=False)[0] == ["S:1"]


def test_search_rerun_keeps_existing_selection(tmp_path):
    p = project_with_scenes(tmp_path)
    p.selection_json.write_text('{"0": ["mine"]}')
    search_project(p, {"s": Src([cand(1)])}, log=lambda m: None)
    assert json.loads(p.selection_json.read_text()) == {"0": ["mine"]}


def test_picker_page_saves_selection(tmp_path):
    p = project_with_scenes(tmp_path)
    search_project(p, {"s": Src([cand(1), cand(2)])}, log=lambda m: None)
    ready = threading.Event()
    urls = []
    t = threading.Thread(target=serve_picker, args=(p,),
                         kwargs=dict(port=0, open_browser=False, on_ready=lambda u: (urls.append(u), ready.set())))
    t.start()
    ready.wait(5)
    page = urllib.request.urlopen(urls[0]).read().decode()
    assert "S:2" in page and "Scène 1" in page
    req = urllib.request.Request(urls[0] + "save", data=json.dumps({"0": ["S:2"], "1": []}).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    urllib.request.urlopen(req).read()
    t.join(5)
    assert not t.is_alive()
    assert json.loads(p.selection_json.read_text()) == {"0": ["S:2"], "1": []}


@respx.mock
def test_download_writes_media_and_credits(tmp_path):
    p = project_with_scenes(tmp_path, n=1)
    p.candidates_json.write_text(json.dumps({"0": [cand(1).model_dump(), cand(2, kind="video", media_url="ia:film").model_dump()]}))
    p.selection_json.write_text(json.dumps({"0": ["S:1", "S:2"]}))
    respx.get("https://media.example/1.jpg").mock(return_value=httpx.Response(200, content=b"jpg"))
    respx.get("https://archive.org/metadata/film").mock(return_value=httpx.Response(200, json={"files": [
        {"name": "film.mpeg", "format": "MPEG2", "size": "900"},
        {"name": "film_512kb.mp4", "format": "512Kb MPEG4", "size": "100"},
        {"name": "film.mp4", "format": "h.264", "size": "500"}]}))
    respx.get("https://archive.org/download/film/film_512kb.mp4").mock(return_value=httpx.Response(200, content=b"mp4"))
    files = download_selection(p)
    assert [f.name[:5] + f.suffix for f in files] == ["00-1-.jpg", "00-2-.mp4"]
    credits = json.loads(p.credits_json.read_text())
    assert credits[0]["license"] == "Public domain" and credits[1]["file"] == files[1].name
    assert credits[0]["scene"] == 0


@respx.mock
def test_changed_selection_downloads_the_new_image(tmp_path):
    p = project_with_scenes(tmp_path, n=1)
    p.candidates_json.write_text(json.dumps({"0": [cand(1).model_dump(), cand(2).model_dump()]}))
    respx.get("https://media.example/1.jpg").mock(return_value=httpx.Response(200, content=b"one"))
    respx.get("https://media.example/2.jpg").mock(return_value=httpx.Response(200, content=b"two"))
    p.selection_json.write_text(json.dumps({"0": ["S:1"]}))
    download_selection(p)
    p.selection_json.write_text(json.dumps({"0": ["S:2"]}))
    files = download_selection(p)
    assert files[0].read_bytes() == b"two"
