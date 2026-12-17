from tuby.models import Claim, Scene, Script
from tuby.project import Project, slugify


def make_script(**kw):
    data = dict(
        title="The Typo That Sank the Mars Climate Orbiter",
        hook="One missing conversion cost NASA $125 million.",
        scenes=[Scene(text="In 1999 a probe reached Mars.", queries=["Mars Climate Orbiter"])],
        claims=[Claim(claim="Lost on 23 September 1999", source="NASA MCO report")],
        description="A tiny unit error.",
        tags=["history"],
        language="en",
        format="short",
    )
    data.update(kw)
    return Script(**data)


def test_slugify_strips_punctuation_and_case():
    assert slugify("The Typo That Sank the Mars Climate Orbiter!") == "the-typo-that-sank-the-mars-climate-orbiter"


def test_slugify_handles_accents():
    assert slugify("Café de Flore, 1887") == "cafe-de-flore-1887"


def test_create_makes_folder_named_after_topic(tmp_path):
    p = Project.create(tmp_path, "Mars Climate Orbiter")
    assert p.root == tmp_path / "mars-climate-orbiter"
    assert p.root.is_dir()
    assert p.media_dir == p.root / "media"


def test_create_avoids_overwriting_existing_folder(tmp_path):
    a = Project.create(tmp_path, "Same topic")
    b = Project.create(tmp_path, "Same topic")
    assert a.root != b.root


def test_save_and_load_script_round_trip(tmp_path):
    p = Project.create(tmp_path, "Mars")
    s = make_script()
    p.save_script(s)
    assert p.script_json.exists() and p.script_md.exists()
    assert p.load_script() == s
