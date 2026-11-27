#!/usr/bin/env python3
"""Fully automated daily Shorts producer: script.txt -> audio -> captions -> LLM scene.json -> MP4 + audit."""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv

from build_video import (
    DEFAULT_CAPTIONS_OUT,
    DEFAULT_PUBLIC_SCENE,
    DEFAULT_VOICE_OUT,
    REPO_ROOT,
    detect_gl_backend,
    resolve_python_exe,
    run_step,
)
from validate_scene import validate_scene_file

DIRECTOR_PROMPT_PATH = REPO_ROOT / "scripts" / "director_prompt.md"


def load_director_system_prompt() -> str:
    """Extract the copy-pasteable system prompt section from director_prompt.md."""
    raw = DIRECTOR_PROMPT_PATH.read_text(encoding="utf-8")
    marker = "## SYSTEM PROMPT"
    if marker in raw:
        after = raw.split(marker, 1)[1]
        lines = after.splitlines()
        return "\n".join(lines[1:]).strip()
    return raw.strip()


def strip_json_fences(text: str) -> str:
    """Remove accidental markdown code fences around JSON output."""
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    return cleaned


def detect_provider(preferred: str) -> str:
    """Pick an available LLM provider from environment variables."""
    env_map = {
        "gemini": os.getenv("GEMINI_API_KEY", "").strip(),
        "openai": os.getenv("OPENAI_API_KEY", "").strip(),
        "anthropic": os.getenv("ANTHROPIC_API_KEY", "").strip(),
    }
    if preferred != "auto":
        if not env_map.get(preferred):
            raise RuntimeError(
                f"Provider '{preferred}' selected, but its API key is missing in .env."
            )
        return preferred

    for name in ("gemini", "openai", "anthropic"):
        if env_map[name]:
            return name

    raise RuntimeError(
        "No LLM API key found in .env (GEMINI_API_KEY, OPENAI_API_KEY, or ANTHROPIC_API_KEY). "
        "Add one to .env for automated directing, pass --scene <path>, or run Option 1 in Antigravity."
    )


def call_llm(
    provider: str,
    model: str | None,
    system_prompt: str,
    user_prompt: str,
    image_path: Path | None = None,
) -> str:
    """Call Gemini, OpenAI, or Anthropic REST API (optionally with an image)."""
    img_b64: str | None = None
    if image_path and image_path.exists():
        img_b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")

    if provider == "gemini":
        api_key = os.environ["GEMINI_API_KEY"].strip()
        chosen_model = model or "gemini-2.5-pro"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{chosen_model}:generateContent"
        parts: list[dict[str, Any]] = [{"text": user_prompt}]
        if img_b64:
            parts.append({"inline_data": {"mime_type": "image/png", "data": img_b64}})
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {
                "temperature": 0.4,
                "responseMimeType": "application/json",
            },
        }
        resp = requests.post(url, params={"key": api_key}, json=payload, timeout=180)
        if resp.status_code != 200:
            raise RuntimeError(f"Gemini API error {resp.status_code}: {resp.text[:400]}")
        data = resp.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]

    if provider == "openai":
        api_key = os.environ["OPENAI_API_KEY"].strip()
        chosen_model = model or "gpt-4.1"
        content: list[dict[str, Any]] = [{"type": "text", "text": user_prompt}]
        if img_b64:
            content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/png;base64,{img_b64}"},
                }
            )
        payload = {
            "model": chosen_model,
            "temperature": 0.4,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": content},
            ],
        }
        resp = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=payload,
            timeout=180,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"OpenAI API error {resp.status_code}: {resp.text[:400]}")
        return resp.json()["choices"][0]["message"]["content"]

    if provider == "anthropic":
        api_key = os.environ["ANTHROPIC_API_KEY"].strip()
        chosen_model = model or "claude-sonnet-4-20250514"
        content_blocks: list[dict[str, Any]] = [{"type": "text", "text": user_prompt}]
        if img_b64:
            content_blocks.append(
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/png",
                        "data": img_b64,
                    },
                }
            )
        payload = {
            "model": chosen_model,
            "max_tokens": 8192,
            "temperature": 0.4,
            "system": system_prompt,
            "messages": [{"role": "user", "content": content_blocks}],
        }
        resp = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=180,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"Anthropic API error {resp.status_code}: {resp.text[:400]}")
        return resp.json()["content"][0]["text"]

    raise ValueError(f"Unsupported provider: {provider}")


def generate_validated_scene(
    provider: str,
    model: str | None,
    script_text: str,
    captions: dict[str, Any],
    scene_out: Path,
    max_retries: int = 3,
) -> dict[str, Any]:
    """Generate scene.json via LLM and self-heal against validate_scene.py errors."""
    system_prompt = load_director_system_prompt()
    target_end = int(captions["durationInFrames"]) + 15

    user_prompt = (
        f"STORY SCRIPT:\n{script_text}\n\n"
        f"TARGET FINAL endFrame: {target_end}\n\n"
        f"CAPTIONS.JSON:\n{json.dumps(captions, indent=2)}\n\n"
        "Direct a complete, vivid 10-14 shot scene.json strictly obeying all allowed enums and rules."
    )

    last_errors: list[str] = []
    for attempt in range(1, max_retries + 1):
        print(f"[DIRECTOR] Generating scene.json via {provider} (attempt {attempt}/{max_retries})...")
        prompt_to_send = user_prompt
        if last_errors:
            prompt_to_send += (
                "\n\nPREVIOUS ATTEMPT FAILED VALIDATION WITH THESE ERRORS (FIX ALL OF THEM):\n"
                + "\n".join(f"- {e}" for e in last_errors)
            )

        raw = call_llm(provider, model, system_prompt, prompt_to_send)
        cleaned = strip_json_fences(raw)
        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            last_errors = [f"Invalid JSON syntax: {exc}"]
            continue

        scene_out.parent.mkdir(parents=True, exist_ok=True)
        scene_out.write_text(json.dumps(parsed, indent=2) + "\n", encoding="utf-8")
        last_errors = validate_scene_file(scene_out, DEFAULT_CAPTIONS_OUT)
        if not last_errors:
            print(f"[DIRECTOR] Validated scene.json ({len(parsed['shots'])} shots).")
            return parsed

        print(f"[DIRECTOR] Validation reported {len(last_errors)} issue(s); retrying...")

    raise RuntimeError(
        "Failed to generate a valid scene.json after "
        f"{max_retries} attempts. Last errors:\n" + "\n".join(last_errors)
    )


def run_vision_critique_pass(
    provider: str,
    model: str | None,
    contact_sheet: Path,
    scene_path: Path,
) -> bool:
    """Inspect the 4x3 contact sheet with a multimodal LLM; return True if scene.json was improved."""
    system_prompt = load_director_system_prompt()
    current_scene = scene_path.read_text(encoding="utf-8")
    critique_prompt = (
        "You are inspecting the 4x3 contact sheet rendered from our 1080x1920 YouTube Short.\n"
        "Audit every tile against this strict checklist:\n"
        "1. Visual diversity across shots and literal acting of the story.\n"
        "2. No actors clipped off the left/right edges of the narrow 9:16 frame.\n"
        "3. Foreground characters well-lit and clearly readable against the background.\n"
        "4. Captions readable and clear of actors/props.\n\n"
        "Return ONLY valid JSON with one of two shapes:\n"
        'Option A (if every shot looks sharp): {"status": "PASS", "notes": "..."}\n'
        'Option B (if framing, lighting, camera, or actor positions need fixes): '
        '{"status": "REVISE", "notes": "...", "scene": <COMPLETE FIXED SCENE.JSON OBJECT>}\n\n'
        f"CURRENT SCENE.JSON:\n{current_scene}"
    )

    print(f"[AUDIT-AI] Inspecting contact sheet {contact_sheet.name} via {provider}...")
    raw = call_llm(provider, model, system_prompt, critique_prompt, image_path=contact_sheet)
    try:
        verdict = json.loads(strip_json_fences(raw))
    except json.JSONDecodeError:
        print("[AUDIT-AI] Could not parse vision response; keeping current render.")
        return False

    status = str(verdict.get("status", "PASS")).upper()
    print(f"[AUDIT-AI] Verdict: {status} — {verdict.get('notes', '')}")
    if status != "REVISE" or "scene" not in verdict:
        return False

    backup = scene_path.read_text(encoding="utf-8")
    scene_path.write_text(json.dumps(verdict["scene"], indent=2) + "\n", encoding="utf-8")
    errors = validate_scene_file(scene_path, DEFAULT_CAPTIONS_OUT)
    if errors:
        print("[AUDIT-AI] Revised scene failed validation; restoring previous valid scene.json:")
        for e in errors:
            print(f"  - {e}")
        scene_path.write_text(backup, encoding="utf-8")
        return False

    print("[AUDIT-AI] Applied validated visual fixes to scene.json; triggering re-render.")
    return True


def main() -> int:
    load_dotenv()
    parser = argparse.ArgumentParser(
        description="Single-command daily Short producer from a story script file."
    )
    parser.add_argument(
        "--script",
        type=Path,
        required=True,
        help="Path to the story script text file (e.g., input/day02_story.txt).",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Output MP4 path (default: out/<script_stem>.mp4).",
    )
    parser.add_argument(
        "--scene",
        type=Path,
        default=None,
        help="Optional pre-written scene.json (skips LLM scene generation).",
    )
    parser.add_argument("--engine", choices=["kokoro", "elevenlabs"], default="kokoro")
    parser.add_argument("--voice", default="am_adam", help="Kokoro voice ID (default: am_adam).")
    parser.add_argument("--speed", type=float, default=1.12, help="TTS speed multiplier (default: 1.12).")
    parser.add_argument(
        "--provider",
        choices=["auto", "gemini", "openai", "anthropic"],
        default="auto",
        help="LLM API provider for directing scene.json (default: auto).",
    )
    parser.add_argument("--model", default=None, help="Optional model override for the LLM provider.")
    parser.add_argument("--max-retries", type=int, default=3, help="JSON validation retries (default: 3).")
    parser.add_argument(
        "--vision-audit",
        action="store_true",
        help="Have the multimodal LLM inspect the rendered contact sheet and auto-fix framing once.",
    )
    parser.add_argument("--skip-tts", action="store_true", help="Reuse existing voice.wav.")
    parser.add_argument("--skip-align", action="store_true", help="Reuse existing captions.json.")
    parser.add_argument("--gl", default=None, help="Remotion WebGL backend override.")
    args = parser.parse_args()

    t0 = time.perf_counter()
    script_path = (REPO_ROOT / args.script).resolve() if not args.script.is_absolute() else args.script.resolve()
    if not script_path.exists():
        print(f"[ERROR] Script not found: {script_path}", file=sys.stderr)
        return 1

    out_path = args.out or Path("out") / f"{script_path.stem}.mp4"
    out_abs = (REPO_ROOT / out_path).resolve() if not out_path.is_absolute() else out_path.resolve()

    py_exe = resolve_python_exe()
    gl_backend = args.gl or detect_gl_backend()

    # 1. TTS
    if not args.skip_tts:
        run_step(
            [
                py_exe,
                str(REPO_ROOT / "scripts" / "generate_audio.py"),
                "--script",
                str(script_path),
                "--out",
                str(DEFAULT_VOICE_OUT),
                "--engine",
                args.engine,
                "--voice",
                args.voice,
                "--speed",
                str(args.speed),
            ],
            label="Step 1/5: Generating Narration Audio",
        )

    # 2. WhisperX Alignment
    if not args.skip_align:
        run_step(
            [
                py_exe,
                str(REPO_ROOT / "scripts" / "align_audio.py"),
                "--audio",
                str(DEFAULT_VOICE_OUT),
                "--out",
                str(DEFAULT_CAPTIONS_OUT),
                "--script",
                str(script_path),
            ],
            label="Step 2/5: Aligning Captions with WhisperX",
        )

    captions = json.loads(DEFAULT_CAPTIONS_OUT.read_text(encoding="utf-8"))
    script_text = script_path.read_text(encoding="utf-8").strip()

    # 3. Direct & Validate scene.json
    provider: str | None = None
    if args.scene:
        src_scene = (REPO_ROOT / args.scene).resolve() if not args.scene.is_absolute() else args.scene.resolve()
        DEFAULT_PUBLIC_SCENE.write_text(src_scene.read_text(encoding="utf-8"), encoding="utf-8")
        errs = validate_scene_file(DEFAULT_PUBLIC_SCENE, DEFAULT_CAPTIONS_OUT)
        if errs:
            print("[ERROR] Provided scene.json failed validation:\n" + "\n".join(errs), file=sys.stderr)
            return 1
    else:
        provider = detect_provider(args.provider)
        generate_validated_scene(
            provider=provider,
            model=args.model,
            script_text=script_text,
            captions=captions,
            scene_out=DEFAULT_PUBLIC_SCENE,
            max_retries=args.max_retries,
        )

    # 4. Render + Contact Sheet Audit via build_video.py
    build_cmd = [
        py_exe,
        str(REPO_ROOT / "scripts" / "build_video.py"),
        "--script",
        str(script_path),
        "--scene",
        str(DEFAULT_PUBLIC_SCENE),
        "--out",
        str(out_abs),
        "--skip-tts",
        "--skip-align",
        "--gl",
        gl_backend,
    ]
    run_step(build_cmd, label="Step 4/5: Rendering MP4 & Generating Contact Sheet")

    contact_sheet = out_abs.parent / f"{out_abs.stem}_contact_sheet.png"

    # 5. Optional Multimodal Vision Self-Heal Pass
    if args.vision_audit and contact_sheet.exists():
        if not provider:
            provider = detect_provider(args.provider)
        if run_vision_critique_pass(provider, args.model, contact_sheet, DEFAULT_PUBLIC_SCENE):
            run_step(build_cmd, label="Step 5/5: Re-Rendering After Vision Critique Fixes")

    elapsed = time.perf_counter() - t0
    print(f"\n[DONE] Daily Short ready in {elapsed:.1f}s:")
    print(f"  MP4           : {out_abs}")
    print(f"  Contact Sheet : {contact_sheet}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
