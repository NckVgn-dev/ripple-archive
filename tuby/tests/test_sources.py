import httpx
import pytest
import respx

from tuby.licenses import normalize
from tuby.sources import internet_archive, loc, wikimedia


@pytest.mark.parametrize("raw,expected", [
    ("Public domain", "Public domain"),
    ("PD-US", "Public domain"),
    ("https://creativecommons.org/publicdomain/mark/1.0/", "Public domain"),
    ("CC0", "CC0"),
    ("http://creativecommons.org/publicdomain/zero/1.0/", "CC0"),
    ("CC BY 4.0", "CC BY 4.0"),
    ("CC BY-SA 4.0", "CC BY-SA 4.0"),
    ("cc-by-sa-3.0", "CC BY-SA 3.0"),
    ("http://creativecommons.org/licenses/by/2.0/", "CC BY 2.0"),
])
def test_normalize_accepts_open_licenses(raw, expected):
    assert normalize(raw) == expected


@pytest.mark.parametrize("raw", ["All rights reserved", "CC BY-NC 4.0", "CC BY-ND 2.0",
                                 "http://creativecommons.org/licenses/by-nc-sa/4.0/", "", None, "Fair use"])
def test_normalize_rejects_everything_else(raw):
    assert normalize(raw) is None


def commons_page(title, license, mime="image/jpeg"):
    return {"title": title, "imageinfo": [{
        "url": f"https://upload.wikimedia.org/{title}", "thumburl": f"https://upload.wikimedia.org/thumb/{title}",
        "descriptionurl": f"https://commons.wikimedia.org/wiki/{title}", "mime": mime,
        "extmetadata": {"LicenseShortName": {"value": license}, "Artist": {"value": "<a href='x'>NASA</a>"},
                        "ObjectName": {"value": title}}}]}


@respx.mock
def test_wikimedia_keeps_licensed_and_drops_unlicensed():
    respx.get(url__startswith="https://commons.wikimedia.org/w/api.php").mock(return_value=httpx.Response(200, json={
        "query": {"pages": {
            "1": commons_page("File:Probe.jpg", "Public domain"),
            "2": commons_page("File:Secret.jpg", "All rights reserved"),
            "3": commons_page("File:Launch.webm", "CC BY-SA 4.0", mime="video/webm"),
        }}}))
    with httpx.Client() as c:
        res = wikimedia.search("mars probe", c)
    assert [r.title for r in res] == ["File:Probe.jpg", "File:Launch.webm"]
    assert res[0].kind == "image" and res[1].kind == "video"
    assert res[0].creator == "NASA" and res[1].license == "CC BY-SA 4.0"


@respx.mock
def test_internet_archive_treats_prelinger_as_public_domain():
    respx.get(url__startswith="https://archive.org/advancedsearch.php").mock(return_value=httpx.Response(200, json={
        "response": {"docs": [
            {"identifier": "film1", "title": "Rocket Film", "collection": ["prelinger"], "mediatype": "movies"},
            {"identifier": "film2", "title": "Unknown", "collection": ["opensource_movies"], "mediatype": "movies"},
            {"identifier": "pic3", "title": "Photo", "licenseurl": "http://creativecommons.org/licenses/by/4.0/",
             "mediatype": "image", "creator": "Jane"},
        ]}}))
    with httpx.Client() as c:
        res = internet_archive.search("rocket", c)
    assert [(r.id, r.kind, r.license) for r in res] == [
        ("ia:film1", "video", "Public domain"), ("ia:pic3", "image", "CC BY 4.0")]
    assert res[0].page_url == "https://archive.org/details/film1"


@respx.mock
def test_loc_keeps_only_no_known_restrictions():
    respx.get(url__startswith="https://www.loc.gov/photos/").mock(return_value=httpx.Response(200, json={
        "results": [
            {"id": "http://www.loc.gov/item/1/", "title": "Ship", "image_url": ["s.jpg", "m.jpg", "l.jpg"],
             "rights_advisory": ["No known restrictions on publication."], "contributor": ["Bain News Service"]},
            {"id": "http://www.loc.gov/item/2/", "title": "Private", "image_url": ["a.jpg"],
             "rights_advisory": ["Rights status not evaluated."]},
            {"id": "http://www.loc.gov/item/3/", "title": "No image", "image_url": [],
             "rights_advisory": ["No known restrictions on publication."]},
        ]}))
    with httpx.Client() as c:
        res = loc.search("ship", c)
    assert len(res) == 1
    r = res[0]
    assert (r.preview_url, r.media_url, r.license, r.creator) == ("s.jpg", "l.jpg", "Public domain", "Bain News Service")


@respx.mock
def test_loc_makes_protocol_relative_image_urls_absolute():
    respx.get(url__startswith="https://www.loc.gov/photos/").mock(return_value=httpx.Response(200, json={
        "results": [{"id": "http://www.loc.gov/item/1/", "title": "Ship",
                     "image_url": ["//tile.loc.gov/s.jpg", "//tile.loc.gov/l.jpg"],
                     "item": {"rights_advisory": "No known restrictions on publication."}}]}))
    with httpx.Client() as c:
        r = loc.search("ship", c)[0]
    assert r.media_url == "https://tile.loc.gov/l.jpg"


@respx.mock
def test_wikimedia_uses_resized_image_not_huge_original():
    page = commons_page("File:Big.tif", "Public domain", mime="image/tiff")
    page["imageinfo"][0]["thumburl"] = "https://upload.wikimedia.org/thumb/a/ab/Big.tif/lossy-page1-2560px-Big.tif.jpg"
    route = respx.get(url__startswith="https://commons.wikimedia.org/w/api.php").mock(
        return_value=httpx.Response(200, json={"query": {"pages": {"1": page}}}))
    with httpx.Client() as c:
        r = wikimedia.search("x", c)[0]
    assert route.calls[0].request.url.params["iiurlwidth"] == "2560"
    assert r.media_url.endswith("2560px-Big.tif.jpg")
    assert "640px-" in r.preview_url
