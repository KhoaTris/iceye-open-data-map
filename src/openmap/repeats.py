"""Find images of the same place taken from the same direction, and tell which of them fit for interferometry."""

from __future__ import annotations

from datetime import datetime
from math import cos, hypot, radians, sin, tan

import numpy as np

from .catalogue import ROOT, read

NEAR_KM = 5.0
SAME_ANGLE = 0.5  # degrees of incidence angle
LIGHT = 299_792_458.0


def distance_km(a: dict, b: dict) -> float:
    east = (a["lon"] - b["lon"] + 180) % 360 - 180
    return hypot((a["lat"] - b["lat"]) * 111.2, east * 111.2 * cos(radians(a["lat"])))


def when(scene: dict) -> datetime:
    return datetime.fromisoformat(scene["time"].replace("Z", "+00:00"))


def groups(scenes: list[dict]) -> list[list[dict]]:
    """Connected sets of scenes that share place, direction, mode and angle."""
    parent = list(range(len(scenes)))

    def top(i: int) -> int:
        while parent[i] != i:
            parent[i] = i = parent[parent[i]]
        return i

    kinds: dict[tuple, list[int]] = {}
    for i, s in enumerate(scenes):
        kinds.setdefault((s["mode"], s["orbit"], s["look"]), []).append(i)
    for members in kinds.values():
        for k, i in enumerate(members):
            for j in members[:k]:
                a, b = scenes[i], scenes[j]
                if abs(a["incidence"] - b["incidence"]) <= SAME_ANGLE and distance_km(a, b) <= NEAR_KM:
                    parent[top(i)] = top(j)
    found: dict[int, list[dict]] = {}
    for i, s in enumerate(scenes):
        found.setdefault(top(i), []).append(s)
    return sorted((sorted(g, key=lambda s: s["time"]) for g in found.values() if len(g) > 1),
                  key=lambda g: (-len(g), g[0]["time"]))


def track(meta: dict) -> tuple[np.ndarray, np.ndarray]:
    states = meta["iceye:orbit_states"]
    return np.array([s["position"] for s in states]), np.array([s["velocity"] for s in states])


def ground_point(scene: dict) -> np.ndarray:
    a, b = 6_378_137.0, 6_356_752.3142
    lat, lon = radians(scene["lat"]), radians(scene["lon"])
    n = a / (1 - (1 - (b / a) ** 2) * sin(lat) ** 2) ** 0.5
    return np.array([n * cos(lat) * cos(lon), n * cos(lat) * sin(lon), n * (b / a) ** 2 * sin(lat)])


def closest(point: np.ndarray, positions: np.ndarray, velocities: np.ndarray) -> np.ndarray:
    """Satellite position when the point is exactly to its side. The track is nearly straight between samples."""
    i = int(np.argmin(np.abs(((point - positions) * velocities).sum(1))))
    p, v = positions[i], velocities[i]
    return p + v * ((point - p) @ v) / (v @ v)


def baseline(scene: dict, first: dict, second: dict) -> tuple[float, float]:
    """Distance between the two orbits at right angles to the line of sight, and the largest useful one, metres."""
    point = ground_point(scene)
    a, b = (closest(point, *track(m)) for m in (first, second))
    sight = point - a
    reach = float(np.linalg.norm(sight))
    sight = sight / reach
    apart = b - a
    across = apart - (apart @ sight) * sight
    along = track(first)[1][0]
    along = along / np.linalg.norm(along)
    across = across - (across @ along) * along
    wave = LIGHT / first["sar:center_frequency"]
    bandwidth = min(first["iceye:processing_bandwidth_range"], second["iceye:processing_bandwidth_range"])
    limit = wave * reach * tan(radians(first["view:incidence_angle"])) * bandwidth / LIGHT
    return float(np.linalg.norm(across)), float(limit)


def describe(group: list[dict], load=read) -> dict:
    """Days and orbit distance against the first image that has complex data."""
    complex_ones = [s for s in group if "SLC" in s["files"]]
    rows = [dict(id=s["id"], days=round((when(s) - when(group[0])).total_seconds() / 86400, 2)) for s in group]
    pairs = 0
    if len(complex_ones) > 1:
        metas = {}
        for s in complex_ones:
            meta = load(f"{ROOT}{s['folder']}/{s['id']}_SLC.json")
            metas[s["id"]] = meta.get("properties", meta)
        reference = complex_ones[0]
        for row in rows:
            if row["id"] in metas and row["id"] != reference["id"]:
                gap, limit = baseline(reference, metas[reference["id"]], metas[row["id"]])
                row["baseline"], row["limit"] = round(gap), round(limit)
        for i, a in enumerate(complex_ones):
            for b in complex_ones[:i]:
                if abs((when(a) - when(b)).total_seconds()) > 3600:
                    gap, limit = baseline(a, metas[a["id"]], metas[b["id"]])
                    pairs += gap < limit / 2
    return dict(images=rows, pairs=int(pairs))
