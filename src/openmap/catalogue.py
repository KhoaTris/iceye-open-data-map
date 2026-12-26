"""Read the open catalogue (STAC) and keep what a person needs to choose an image."""

from __future__ import annotations

import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = "https://iceye-open-data-catalog.s3.us-west-2.amazonaws.com/"
MODES = {"stripmap": "Strip", "stacks": "Strip", "scan": "Scan", "scan-wide": "Scan Wide", "spot": "Spot",
         "spot-fine": "Spot Fine", "spot-precise": "Spot Precise", "spot-extended-area": "Spot Extended Area",
         "dwell": "Dwell", "dwell-fine": "Dwell Fine", "dwell-precise": "Dwell Precise"}
FILES = {"grd-cog": "GRD", "slc-cog": "SLC", "csi-cog": "CSI", "vid-mp4": "VID"}


def full(link: str) -> str:
    """The catalogue leaves the region out of its links; with the region they work in every tool."""
    return ROOT + link.split(".amazonaws.com/", 1)[1] if ".amazonaws.com/" in link else link


def read(link: str, tries: int = 3) -> dict:
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(full(link), timeout=60) as f:
                return json.load(f)
        except OSError:
            if attempt == tries - 1:
                raise
    raise AssertionError


def size_mb(link: str) -> int | None:
    request = urllib.request.Request(full(link), method="HEAD")
    try:
        with urllib.request.urlopen(request, timeout=60) as f:
            return round(int(f.headers["Content-Length"]) / 1e6)
    except (OSError, TypeError):
        return None


def item_links() -> list[str]:
    links = read(ROOT + "collections/iceye-sar.json")["links"]
    return [v["href"] for v in links if v["rel"] == "item" and v.get("title", "").startswith("ICEYE_")]


def simplify(item: dict, sizes=size_mb) -> dict:
    p = item["properties"]
    ring = item["geometry"]["coordinates"][0]
    folder = next(v["href"] for k, v in item["assets"].items() if k.endswith("-cog"))
    kind = folder.split("/data/", 1)[1].split("/", 1)[0]
    centre = p["proj:centroid"]
    return dict(
        id=item["id"], time=p["datetime"][:19] + "Z", satellite=p["platform"].removeprefix("ICEYE-"),
        code=item["id"].rsplit("_", 1)[1], mode=MODES.get(kind, kind),
        lat=round(centre["lat"], 4), lon=round(centre["lon"], 4),
        ring=[[round(x, 4), round(y, 4)] for x, y, *_ in ring[:-1]],
        incidence=round(p["view:incidence_angle"], 2), orbit=p["sat:orbit_state"], look=p["sar:observation_direction"],
        files={name: sizes(item["assets"][key]["href"]) for key, name in FILES.items() if key in item["assets"]},
        folder=full(folder).rsplit("/", 1)[0].removeprefix(ROOT))


def collect(known: Path | None = None) -> list[dict]:
    """All scenes. Scenes that are already in ``known`` are not read again."""
    old = {}
    if known and known.exists():
        old = {s["id"]: s for s in json.loads(known.read_text(encoding="utf-8"))["scenes"]}
    links = item_links()
    names = [link.rsplit("/", 1)[1].removesuffix(".json") for link in links]
    fresh = [link for link, name in zip(links, names) if name not in old]
    with ThreadPoolExecutor(16) as pool:
        new = [simplify(item) for item in pool.map(read, fresh)]
    print(f"{len(names)} scenes in the catalogue, {len(new)} new")
    return sorted([old[n] for n in names if n in old] + new, key=lambda s: s["time"], reverse=True)
