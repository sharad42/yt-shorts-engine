#!/usr/bin/env python3
"""Schema and semantic validator for Balsa 3D v2 scene.json (Workstream 1 features).

Leaves v1 scripts/validate_scene.py completely untouched while checking v2 PoseBeats,
ReactionPoseLibrary presets, PropInteractionController actions, ForegroundParallaxSlots,
room environment kits, and shot timing consistency.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

VALID_ENVS = {
    "navy",
    "naval",
    "radar",
    "industrial",
    "lab",
    "executive_office",
    "warehouse_dock",
    "trading_floor",
    "courtroom",
    "street_alley",
    "hook_cut_more_office",
    "berlin_boardroom",
    "michigan_chem_lab",
    "ocean",
    "port_dock",
    "storefront_alley",
    "profit_office",
    "crate_warehouse",
    "castle_courtyard",
    "cartel_office",
    "tim_garage_interior",
    "tim_garage_exterior",
    "mega_tire_showroom",
    "mega_tire_rooftop",
    "mega_tire_shuttered",
    "tim_vs_rex_silhouettes",
}
VALID_POSES = {
    "neutral",
    "smirk",
    "furious_slam",
    "jaw_drop",
    "sweat_panic",
    "mocking_laugh",
    "eyebrow_squash",
}
VALID_PROP_ACTIONS = {"slide_across_desk", "slam_prop", "hold_sign", "hold_ledger"}
VALID_FG_SLOTS = {
    "desk_edge",
    "barrel",
    "coins",
    "bookshelf",
    "flasks",
    "crate",
    "wrench",
    "espresso_cup",
    "steering_wheel",
    "smartphones",
}


def validate_scene_dict(scene: dict) -> list[str]:
    errors: list[str] = []
    if scene.get("fps", 30) != 30:
        errors.append(f"Expected fps=30, got {scene.get('fps')}")
    w, h = scene.get("width", 1080), scene.get("height", 1920)
    if (w, h) != (1080, 1920):
        errors.append(f"Expected 1080x1920 canvas, got {w}x{h}")

    shots = scene.get("shots")
    if not isinstance(shots, list) or not shots:
        errors.append("Scene must define a non-empty shots list.")
        return errors

    prev_end = 0
    for idx, shot in enumerate(shots):
        sid = shot.get("id", f"shot-{idx}")
        sf = shot.get("startFrame")
        ef = shot.get("endFrame")
        if not isinstance(sf, int) or not isinstance(ef, int) or ef <= sf:
            errors.append(f"Shot {sid}: invalid frame range {sf}..{ef}")
            continue
        if sf < prev_end:
            errors.append(f"Shot {sid}: startFrame {sf} overlaps previous endFrame {prev_end}")
        prev_end = ef

        env = shot.get("environment")
        if isinstance(env, dict):
            theme = env.get("theme")
        elif isinstance(env, str):
            theme = env
        else:
            theme = None
        if theme is not None and theme not in VALID_ENVS:
            errors.append(f"Shot {sid}: unknown environment {theme!r}")

        for slot in shot.get("foregroundSlots") or []:
            kind = slot.get("kind")
            if kind not in VALID_FG_SLOTS:
                errors.append(f"Shot {sid}: unknown foregroundSlot kind {kind!r}")

        for actor in shot.get("actors") or []:
            aid = actor.get("id", "actor")
            pose = actor.get("pose")
            if pose is not None and pose not in VALID_POSES:
                errors.append(f"Shot {sid} actor {aid}: invalid pose {pose!r}")
            prev_u = -0.01
            for beat in actor.get("poseBeats") or []:
                bu = beat.get("u")
                bp = beat.get("pose")
                if bp not in VALID_POSES:
                    errors.append(f"Shot {sid} actor {aid}: invalid poseBeat pose {bp!r}")
                if not isinstance(bu, (int, float)) or bu < 0.0 or bu > 1.0:
                    errors.append(f"Shot {sid} actor {aid}: poseBeat u={bu} outside [0.0, 1.0]")
                elif bu < prev_u:
                    errors.append(f"Shot {sid} actor {aid}: poseBeats out of chronological u order at {bu}")
                if isinstance(bu, (int, float)):
                    prev_u = float(bu)

            pi = actor.get("propInteraction")
            if pi is not None:
                ptype = pi.get("type")
                if ptype not in VALID_PROP_ACTIONS:
                    errors.append(f"Shot {sid} actor {aid}: invalid propInteraction type {ptype!r}")
                su = pi.get("startU")
                eu = pi.get("endU")
                if su is not None and (not isinstance(su, (int, float)) or not (0.0 <= su <= 1.0)):
                    errors.append(f"Shot {sid} actor {aid}: invalid propInteraction startU={su}")
                if eu is not None and (not isinstance(eu, (int, float)) or not (0.0 <= eu <= 1.0)):
                    errors.append(f"Shot {sid} actor {aid}: invalid propInteraction endU={eu}")
                if isinstance(su, (int, float)) and isinstance(eu, (int, float)) and eu < su:
                    errors.append(f"Shot {sid} actor {aid}: propInteraction endU {eu} < startU {su}")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Balsa 3D v2 scene.json schema & Workstream 1 extensions.")
    parser.add_argument("--scene", type=Path, required=True)
    args = parser.parse_args()

    scene = json.loads(args.scene.read_text(encoding="utf-8"))
    errors = validate_scene_dict(scene)
    if errors:
        for err in errors:
            print(f"[SCENE_V2 ERROR] {err}", file=sys.stderr)
        return 1
    print(f"[SCENE_V2 PASS] {args.scene} validated ({len(scene.get('shots', []))} shots, 0 errors).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
