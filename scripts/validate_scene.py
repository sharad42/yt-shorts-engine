#!/usr/bin/env python3
"""Strict validator for V2 cinematic shot-list scene.json."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from jsonschema import Draft7Validator

REPO_ROOT = Path(__file__).resolve().parent.parent
SFX_DIR = REPO_ROOT / "video-engine" / "public" / "sfx"

ENVIRONMENTS = [
    "fortress_battlements",
    "enemy_camp_shore",
    "war_room_tent",
    "river_fog_fleet",
    "boat_deck_closeup",
    "arrow_storm_volley",
    "sunrise_river_return",
    "stone_fortress_wall",
    "finance_hills",
    "java_sea_trapped",
    "enemy_patrol_strait",
    "minesweeper_aft_deck",
    "ship_bridge_interior",
    "jungle_cove_midnight",
    "camouflage_deck_montage",
    "hull_painting_closeup",
    "sunrise_volcanic_shore",
    "engine_canopy_hideout",
    "cockpit_pov_islands",
    "night_island_steaming",
    "australian_harbor_arrival",
    "brick_warehouse",
    "michigan_chem_lab",
    "us_port_dock",
    "berlin_boardroom",
    "dow_storefront_alley",
    "dow_profit_office",
    "warehouse_repack_dock",
    "cartel_lever_scale",
    "castle_courtyard_analogy",
    "hook_plunger_scale",
    "hook_cut_more_office",
    "cartel_trading_office",
]

ACTOR_ROLES = [
    "general",
    "soldier",
    "drummer",
    "enemy_general",
    "enemy_archer",
    "straw_dummy",
    "dutch_captain",
    "dutch_sailor",
    "japanese_pilot",
    "dockworker",
    "herbert_dow",
    "german_envoy",
    "cartel_boss",
    "secret_agent",
]

MOODS = ["neutral", "shocked", "angry", "smug", "thinking", "celebrating", "wink"]

ACTIONS = [
    "idle_breathe",
    "walk",
    "run_flee",
    "command_point",
    "talk_gesticulate",
    "beat_drum",
    "draw_and_fire_bow",
    "panic_flail",
    "cheer_jump",
    "row_oar",
    "stand_still_dummy",
    "grip_railing",
    "captain_map_plan",
    "chop_axe",
    "carry_branch",
    "paint_hull",
    "pull_throttle",
    "crouch_freeze",
    "pilot_steer",
    "salute_cheer",
    "slide_cash",
    "tag_crate",
    "slam_ledger",
    "stamp_sheet",
    "laugh_back",
    "flip_sign",
    "roll_barrel",
    "slam_fists_table",
    "lean_back_smug",
    "pry_barrel",
    "scrape_label",
    "pull_lever",
    "catch_arrows",
    "toss_coin",
    "slam_plunger",
    "push_note",
    "glare_desk",
]

HELD_PROPS = [
    "none",
    "bow",
    "arrow",
    "drumstick_pair",
    "spear",
    "sword",
    "torch",
    "scroll",
    "cup",
    "axe",
    "rope_coil",
    "palm_branch",
    "paint_brush",
    "paint_bucket",
    "binoculars",
    "wrench",
    "lantern",
    "cash_stack",
    "leather_ledger",
    "shipping_stamp",
    "cigar",
    "crowbar",
    "putty_knife",
    "gold_coin",
    "gold_arrow",
]

CROWD_TYPES = [
    "enemy_soldiers",
    "enemy_archers",
    "straw_dummies",
    "friendly_soldiers",
    "war_boats",
    "dutch_sailors",
    "dockworkers",
]

FX_TYPES = [
    "arrow_volley",
    "floating_fog",
    "water_ripples",
    "fire_embers",
    "drum_shockwaves",
    "impaled_arrows",
    "signal_flares",
    "searchlights",
    "ocean_spray",
    "falling_leaves",
]

VEC3_SCHEMA = {
    "type": "array",
    "items": {"type": "number"},
    "minItems": 3,
    "maxItems": 3,
}

SCENE_JSON_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["fps", "bgmTrack", "shots"],
    "properties": {
        "fps": {"type": "integer", "enum": [30]},
        "bgmTrack": {"type": "string", "minLength": 1},
        "bgmVolume": {"type": "number", "minimum": 0, "maximum": 1},
        "ambientBedTrack": {"type": "string", "minLength": 1},
        "ambientBedVolume": {"type": "number", "minimum": 0, "maximum": 1},
        "appendThumbnailFrames": {"type": "boolean"},
        "thumbnailFile": {"type": "string", "minLength": 1},
        "shots": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "id",
                    "startFrame",
                    "endFrame",
                    "environment",
                    "lighting",
                    "camera",
                    "actors",
                ],
                "properties": {
                    "id": {"type": "string", "minLength": 1},
                    "startFrame": {"type": "integer", "minimum": 0},
                    "endFrame": {"type": "integer", "minimum": 1},
                    "environment": {"type": "string", "enum": ENVIRONMENTS},
                    "lighting": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": [
                            "skyTop",
                            "skyBottom",
                            "fogColor",
                            "fogDensity",
                            "moonVisible",
                        ],
                        "properties": {
                            "skyTop": {"type": "string", "minLength": 4},
                            "skyBottom": {"type": "string", "minLength": 4},
                            "fogColor": {"type": "string", "minLength": 4},
                            "fogDensity": {"type": "number", "minimum": 0, "maximum": 0.25},
                            "moonVisible": {"type": "boolean"},
                            "sunriseProgress": {"type": "number", "minimum": 0, "maximum": 1},
                        },
                    },
                    "camera": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["from", "to", "lookAtFrom", "lookAtTo"],
                        "properties": {
                            "from": VEC3_SCHEMA,
                            "to": VEC3_SCHEMA,
                            "lookAtFrom": VEC3_SCHEMA,
                            "lookAtTo": VEC3_SCHEMA,
                            "fov": {"type": "number", "minimum": 22, "maximum": 85},
                            "shakeIntensity": {"type": "number", "minimum": 0, "maximum": 1.5},
                            "whipOut": {"type": "number", "minimum": -1.5, "maximum": 1.5},
                            "keyframes": {
                                "type": "array",
                                "minItems": 2,
                                "maxItems": 12,
                                "items": {
                                    "type": "object",
                                    "additionalProperties": False,
                                    "required": ["u", "pos", "lookAt"],
                                    "properties": {
                                        "u": {"type": "number", "minimum": 0, "maximum": 1},
                                        "pos": VEC3_SCHEMA,
                                        "lookAt": VEC3_SCHEMA,
                                        "fov": {"type": "number", "minimum": 22, "maximum": 85},
                                        "roll": {"type": "number", "minimum": -0.45, "maximum": 0.45},
                                        "spring": {"type": "boolean"},
                                    },
                                },
                            },
                        },
                    },
                    "actors": {
                        "type": "array",
                        "minItems": 0,
                        "maxItems": 30,
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": [
                                "id",
                                "role",
                                "mood",
                                "action",
                                "startPos",
                                "endPos",
                                "rotationY",
                            ],
                            "properties": {
                                "id": {"type": "string", "minLength": 1},
                                "role": {"type": "string", "enum": ACTOR_ROLES},
                                "mood": {"type": "string", "enum": MOODS},
                                "action": {"type": "string", "enum": ACTIONS},
                                "startPos": VEC3_SCHEMA,
                                "endPos": VEC3_SCHEMA,
                                "rotationY": {"type": "number"},
                                "scale": {"type": "number", "minimum": 0.3, "maximum": 3.0},
                                "heldProp": {"type": "string", "enum": HELD_PROPS},
                                "talking": {"type": "boolean"},
                                "impaledArrows": {"type": "integer", "minimum": 0, "maximum": 20},
                            },
                        },
                    },
                    "crowds": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["id", "type", "count", "origin", "spread"],
                            "properties": {
                                "id": {"type": "string", "minLength": 1},
                                "type": {"type": "string", "enum": CROWD_TYPES},
                                "count": {"type": "integer", "minimum": 1, "maximum": 300},
                                "origin": VEC3_SCHEMA,
                                "spread": {
                                    "type": "array",
                                    "items": {"type": "number", "exclusiveMinimum": 0},
                                    "minItems": 2,
                                    "maxItems": 2,
                                },
                                "facingY": {"type": "number"},
                                "impaledPerActor": {"type": "integer", "minimum": 0, "maximum": 12},
                            },
                        },
                    },
                    "fx": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["type"],
                            "properties": {
                                "type": {"type": "string", "enum": FX_TYPES},
                                "intensity": {"type": "number", "minimum": 0, "maximum": 3},
                                "count": {"type": "integer", "minimum": 1, "maximum": 300},
                            },
                        },
                    },
                    "sfx": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["frameOffset", "file"],
                            "properties": {
                                "frameOffset": {"type": "integer", "minimum": 0},
                                "file": {"type": "string", "minLength": 1},
                                "volume": {"type": "number", "minimum": 0, "maximum": 1.5},
                                "durationFrames": {"type": "integer", "minimum": 6, "maximum": 240},
                            },
                        },
                    },
                    "callout": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["text"],
                        "properties": {
                            "text": {"type": "string", "minLength": 1},
                            "subtext": {"type": "string"},
                            "color": {"type": "string", "enum": ["gold", "emerald", "crimson"]},
                        },
                    },
                },
            },
        },
    },
}


def validate_scene_file(scene_path: Path, captions_path: Path | None = None) -> list[str]:
    """Return human-readable validation errors for V2 scene.json (empty list = valid)."""
    errors: list[str] = []

    if not scene_path.exists():
        return [f"Scene file does not exist: {scene_path}"]

    try:
        scene = json.loads(scene_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"Invalid JSON in {scene_path}: {exc}"]

    validator = Draft7Validator(SCENE_JSON_SCHEMA)
    for err in sorted(validator.iter_errors(scene), key=lambda e: list(e.path)):
        loc = ".".join(str(p) for p in err.path) or "<root>"
        errors.append(f"Schema error at '{loc}': {err.message}")

    if errors:
        return errors

    bgm = scene["bgmTrack"]
    if bgm != "none" and not (SFX_DIR / bgm).exists():
        errors.append(f"bgmTrack file missing from video-engine/public/sfx/: {bgm}")

    bed = scene.get("ambientBedTrack")
    if bed and bed != "none" and not (SFX_DIR / bed).exists():
        errors.append(f"ambientBedTrack file missing from video-engine/public/sfx/: {bed}")

    if scene.get("appendThumbnailFrames") and scene.get("thumbnailFile"):
        thumb_path = REPO_ROOT / "video-engine" / "public" / scene["thumbnailFile"]
        if not thumb_path.exists():
            errors.append(f"thumbnailFile missing from video-engine/public/: {scene['thumbnailFile']}")

    shots = scene["shots"]
    seen_ids: set[str] = set()
    prev_end = 0

    for idx, shot in enumerate(shots):
        sid = shot["id"]
        if sid in seen_ids:
            errors.append(f"Duplicate shot id '{sid}' at shots[{idx}]")
        seen_ids.add(sid)

        sf = shot["startFrame"]
        ef = shot["endFrame"]
        if sf >= ef:
            errors.append(f"Shot '{sid}' has startFrame ({sf}) >= endFrame ({ef})")
        if idx == 0 and sf > 0:
            errors.append(f"First shot '{sid}' must start at frame 0 (got {sf})")
        if sf < prev_end:
            errors.append(
                f"Shot '{sid}' overlaps previous shot (startFrame={sf} < prev endFrame={prev_end})"
            )
        if sf - prev_end > 60:
            errors.append(f"Gap of {sf - prev_end} frames before shot '{sid}'")
        prev_end = ef

        for cue in shot.get("sfx", []):
            sfx_file = cue["file"]
            if not (SFX_DIR / sfx_file).exists():
                errors.append(
                    f"Shot '{sid}' references missing SFX file 'video-engine/public/sfx/{sfx_file}'"
                )

    if captions_path and captions_path.exists():
        try:
            captions = json.loads(captions_path.read_text(encoding="utf-8"))
            target_frames = int(captions.get("durationInFrames", 0))
            if target_frames > 0:
                max_allowed = target_frames + 30
                if shots[-1]["endFrame"] > max_allowed:
                    errors.append(
                        f"Last shot endFrame ({shots[-1]['endFrame']}) exceeds video duration ({max_allowed})"
                    )
                if target_frames - shots[-1]["endFrame"] > 120:
                    errors.append(
                        f"Shots end {target_frames - shots[-1]['endFrame']} frames before audio ends (>120 dead gap)"
                    )
        except Exception as exc:
            errors.append(f"Could not inspect captions file {captions_path}: {exc}")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate V2 shot-list scene.json.")
    parser.add_argument(
        "scene",
        nargs="?",
        type=Path,
        default=Path("video-engine/public/scene.json"),
        help="Path to scene.json.",
    )
    parser.add_argument(
        "--captions",
        type=Path,
        default=Path("video-engine/public/audio/captions.json"),
        help="Optional captions.json path for duration checks.",
    )
    args = parser.parse_args()

    errors = validate_scene_file(args.scene, args.captions)
    if errors:
        print(f"[INVALID] {args.scene} failed validation ({len(errors)} error(s)):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    data = json.loads(args.scene.read_text(encoding="utf-8"))
    envs = sorted({s["environment"] for s in data["shots"]})
    print(
        f"[VALID] {args.scene} passed ({len(data['shots'])} shots, "
        f"{len(envs)} environments, bgm={data['bgmTrack']}, "
        f"frames=0..{data['shots'][-1]['endFrame']})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
