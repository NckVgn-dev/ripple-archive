import os

from tuby.models import Scene
from tuby.project import Project
from tuby.scriptmd import from_markdown, to_markdown
from test_project import make_script


def two_scene_script():
    return make_script(scenes=[
        Scene(text="First scene text.", queries=["a", "b"]),
        Scene(text="Second scene text.", queries=["c"]),
    ])


def test_markdown_round_trip_is_lossless():
    s = two_scene_script()
    assert from_markdown(to_markdown(s), s) == s


def test_removing_a_scene_in_markdown_removes_it():
    s = two_scene_script()
    md = to_markdown(s)
    start = md.index("## Scène 2")
    end = md.index("## Beweringen")
    edited = from_markdown(md[:start] + md[end:], s)
    assert [x.text for x in edited.scenes] == ["First scene text."]


def test_edited_text_title_and_queries_survive():
    s = two_scene_script()
    md = (to_markdown(s)
          .replace("First scene text.", "Rewritten by hand,\nover two lines.")
          .replace("Zoektermen: a; b", "Zoektermen: new query")
          .replace("# The Typo", "# A Typo"))
    edited = from_markdown(md, s)
    assert edited.scenes[0].text == "Rewritten by hand, over two lines."
    assert edited.scenes[0].queries == ["new query"]
    assert edited.title.startswith("A Typo")
    assert edited.description == s.description  # not in markdown: kept from base


def test_load_script_prefers_newer_markdown(tmp_path):
    p = Project.create(tmp_path, "x")
    s = two_scene_script()
    p.save_script(s)
    p.script_md.write_text(to_markdown(s).replace("Second scene text.", "Changed."), encoding="utf-8")
    t = os.path.getmtime(p.script_json) + 5
    os.utime(p.script_md, (t, t))
    assert p.load_script().scenes[1].text == "Changed."
