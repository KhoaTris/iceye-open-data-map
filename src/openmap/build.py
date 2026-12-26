"""Write docs/data/scenes.json, the only file the web page needs besides itself."""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from . import catalogue, places, repeats


def summary(scenes: list[dict], found: list[dict]) -> dict:
    return dict(scenes=len(scenes), first=min(s["time"] for s in scenes)[:10], last=max(s["time"] for s in scenes)[:10],
                satellites=len({s["satellite"] for s in scenes}), countries=len({s["place"].removeprefix("Sea near ") for s in scenes} - {"Open sea"}),
                complex=sum("SLC" in s["files"] for s in scenes), modes=dict(Counter(s["mode"] for s in scenes).most_common()),
                repeat_views=len(found), repeat_images=sum(len(g["images"]) for g in found),
                interferometric_pairs=sum(g["pairs"] for g in found),
                views_with_pairs=sum(g["pairs"] > 0 for g in found))


def build(target: Path) -> dict:
    scenes = catalogue.collect(target)
    if any("place" not in s for s in scenes):
        places.name_places(scenes, places.borders())
    found = []
    for number, group in enumerate(repeats.groups(scenes)):
        found.append(repeats.describe(group) | {"place": group[0]["place"], "mode": group[0]["mode"]})
    data = dict(updated=datetime.now(timezone.utc).date().isoformat(), root=catalogue.ROOT, scenes=scenes, repeats=found)
    data["summary"] = summary(scenes, found)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return data["summary"]
