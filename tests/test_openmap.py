import json
from pathlib import Path

import numpy as np
import pytest
from shapely.geometry import box

from openmap import build, catalogue, places, repeats

ITEM = {
    "id": "ICEYE_ABC123_20260211T021259Z_1_X53_SM",
    "geometry": {"coordinates": [[[1, 0, 0], [2, 0, 0], [2, 1, 0], [1, 1, 0], [1, 0, 0]]]},
    "properties": {"datetime": "2026-02-11T02:13:04.543Z", "platform": "ICEYE-X53", "proj:centroid": {"lat": 0.5, "lon": 1.5},
                   "view:incidence_angle": 25.93, "sat:orbit_state": "ascending", "sar:observation_direction": "right"},
    "assets": {"grd-cog": {"href": "https://bucket.s3.amazonaws.com/data/stacks/tenerife/ICEYE_ABC123/x_GRD.tif"},
               "slc-cog": {"href": "https://bucket.s3.amazonaws.com/data/stacks/tenerife/ICEYE_ABC123/x_SLC.tif"},
               "slc-json": {"href": "https://bucket.s3.amazonaws.com/data/stacks/tenerife/ICEYE_ABC123/x_SLC.json"}}}


def scene(number=0, **new):
    base = dict(id=f"S{number}", time=f"2026-02-{11 + number:02d}T02:13:00Z", satellite="X53", mode="Strip", lat=28.0, lon=-16.6,
                incidence=25.9, orbit="ascending", look="right", files={"GRD": 1, "SLC": 2}, folder="data/x", place="Spain", ring=[[0, 0]] * 4)
    return base | new


def test_item_becomes_a_short_record():
    s = catalogue.simplify(ITEM, sizes=lambda link: 7)
    assert (s["mode"], s["code"], s["satellite"], s["time"]) == ("Strip", "SM", "X53", "2026-02-11T02:13:04Z")
    assert s["files"] == {"GRD": 7, "SLC": 7}
    assert s["folder"] == "data/stacks/tenerife/ICEYE_ABC123"
    assert s["ring"] == [[1, 0], [2, 0], [2, 1], [1, 1]]


def test_links_get_the_region():
    assert catalogue.full("https://bucket.s3.amazonaws.com/a/b.json") == catalogue.ROOT + "a/b.json"


def test_only_new_scenes_are_read(tmp_path, monkeypatch):
    old = scene(1)
    (tmp_path / "scenes.json").write_text(json.dumps({"scenes": [old]}))
    monkeypatch.setattr(catalogue, "item_links", lambda: ["http://a/S1.json", "http://a/ICEYE_ABC123_20260211T021259Z_1_X53_SM.json"])
    asked = []
    monkeypatch.setattr(catalogue, "read", lambda link: asked.append(link) or ITEM)
    monkeypatch.setattr(catalogue, "simplify", lambda item: scene(0, id=item["id"]))
    found = catalogue.collect(tmp_path / "scenes.json")
    assert len(found) == 2 and len(asked) == 1
    assert found[0]["id"] == "S1"  # newest first


def test_same_view_needs_place_direction_mode_and_angle():
    a = scene(0)
    assert len(repeats.groups([a, scene(1, lat=28.03)])) == 1
    for other in (dict(lat=28.2), dict(orbit="descending"), dict(look="left"), dict(mode="Spot"), dict(incidence=27.0)):
        assert repeats.groups([a, scene(1, **other)]) == []


def test_date_line():
    assert repeats.distance_km(scene(lat=0, lon=179.99), scene(lat=0, lon=-179.99)) == pytest.approx(2.2, abs=0.05)


def orbit(east, up=0.0):
    """A satellite flying north, 600 km up, 300 km west of a point at 0 N 0 E."""
    x, y = 6_378_137.0 + 600_000 + up, -300_000.0 + east
    t = np.arange(-5, 6) * 1.0
    return {"iceye:orbit_states": [dict(position=[x, y, 7000 * k], velocity=[0, 0, 7000]) for k in t],
            "sar:center_frequency": 9.65e9, "iceye:processing_bandwidth_range": 150e6, "view:incidence_angle": 26.565}


def test_baseline_is_measured_across_the_line_of_sight():
    here = scene(lat=0.0, lon=0.0)
    gap, limit = repeats.baseline(here, orbit(0), orbit(100))
    assert gap == pytest.approx(100 * np.cos(np.radians(26.565)), abs=0.1)
    assert limit == pytest.approx(0.031066 * np.hypot(600e3, 300e3) * 0.5 * 150e6 / 299_792_458, rel=1e-3)
    # moving straight towards the point changes nothing
    gap, _ = repeats.baseline(here, orbit(0), orbit(100, up=-200))
    assert gap == pytest.approx(0, abs=0.1)


def test_pairs_leave_out_images_of_the_same_pass():
    group = [scene(0), scene(1), scene(1, id="S1b", time="2026-02-12T02:13:20Z")]
    metas = {"S0": orbit(0), "S1": orbit(100), "S1b": orbit(110)}
    found = repeats.describe(group, load=lambda link: metas[link.rsplit("/", 1)[1].removesuffix("_SLC.json")])
    assert found["pairs"] == 2
    assert found["images"][1]["days"] == 1


def test_places():
    scenes = [scene(0, lat=0.5, lon=0.5), scene(1, lat=0.5, lon=1.5), scene(2, lat=40, lon=40)]
    places.name_places(scenes, (["Landia"], [box(0, 0, 1, 1)]))
    assert [s["place"] for s in scenes] == ["Landia", "Sea near Landia", "Open sea"]


def test_the_published_index_is_complete():
    data = json.loads((Path(__file__).parents[1] / "docs" / "data" / "scenes.json").read_text(encoding="utf-8"))
    ids = [s["id"] for s in data["scenes"]]
    assert len(ids) == len(set(ids)) == data["summary"]["scenes"]
    assert all(len(s["ring"]) == 4 and s["files"] and s["place"] for s in data["scenes"])
    assert all(image["id"] in set(ids) for g in data["repeats"] for image in g["images"])
    assert build.summary(data["scenes"], data["repeats"]) == data["summary"]
