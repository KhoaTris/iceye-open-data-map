"""Country of every scene, from the free Natural Earth borders."""

from __future__ import annotations

import json
import urllib.request

from shapely import STRtree, points
from shapely.geometry import shape

BORDERS = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson"
NEAR = 3.0  # degrees: a scene at sea gets the nearest country within this distance


def borders() -> tuple[list[str], list]:
    with urllib.request.urlopen(BORDERS, timeout=120) as f:
        features = json.load(f)["features"]
    return [f["properties"]["NAME_LONG"] for f in features], [shape(f["geometry"]) for f in features]


def name_places(scenes: list[dict], countries: tuple[list[str], list]) -> None:
    names, areas = countries
    tree = STRtree(areas)
    for scene, point in zip(scenes, points([[s["lon"], s["lat"]] for s in scenes])):
        inside = [i for i in tree.query(point, predicate="intersects")]
        if inside:
            scene["place"] = names[inside[0]]
            continue
        near = tree.query_nearest(point, max_distance=NEAR)
        scene["place"] = f"Sea near {names[near[0]]}" if len(near) else "Open sea"
