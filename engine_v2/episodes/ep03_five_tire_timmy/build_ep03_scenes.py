#!/usr/bin/env python3
"""Generate ep03_five_tire_timmy scene.json, custom GSAP HUD/Frosted compositions, and manifest.json."""

from __future__ import annotations

import html as html_lib
import json
import math
import subprocess
import sys
from pathlib import Path

EP_DIR = Path(__file__).resolve().parent
V2_ROOT = EP_DIR.parent.parent
REPO_ROOT = V2_ROOT.parent
if str(V2_ROOT) not in sys.path:
    sys.path.insert(0, str(V2_ROOT))

from lib.episode_builder import THUMB_TAIL_SEC, build_episode_index_html, ensure_episode_dirs  # noqa: E402

FPS = 30


def _hud_shell(comp_id: str, duration: float, styles: str, body_html: str, script_js: str, with_top_scrim: bool = True) -> str:
    scrim_div = '<div class="top-scrim" data-layout-ignore></div>\n    ' if with_top_scrim else ""
    scrim_css = (
        ".top-scrim { position: absolute; top: 0; left: 0; right: 0; height: 540px; "
        "background: linear-gradient(180deg, rgba(4, 11, 22, 0.72) 0%, rgba(4, 11, 22, 0.34) 60%, rgba(4, 11, 22, 0.0) 100%); }\n    "
        if with_top_scrim
        else ""
    )
    return f"""<!doctype html>
<html lang="en">
<template>
  <style>
    #root {{ position: absolute; inset: 0; pointer-events: none; font-family: 'Montserrat', sans-serif; color: #f8fafc; overflow: hidden; }}
    {scrim_css}{styles}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-width="1080" data-height="1920">
    {scrim_div}<div id="{comp_id}-clip" class="clip" data-start="0" data-duration="{duration:.4f}" data-track-index="0" style="position: absolute; inset: 0;">
      {body_html}
    </div>
  </div>
  <script>
    window.__timelines = window.__timelines || {{}};
    const tl = gsap.timeline({{ paused: true }});
    {script_js}
    window.__timelines["{comp_id}"] = tl;
  </script>
</template>
</html>
"""


def write_all_huds(comp_dir: Path, windows: dict[str, tuple[float, float]]) -> list[dict]:
    """Create all storyboard-matched GSAP HUDs & Hybrid Frosted Overlays clamped inside top:265-285px, left>=120px, right>=200px."""
    huds: list[dict] = []

    def add_hud(comp_id: str, start: float, end: float, styles: str, body: str, js: str, with_scrim: bool = True) -> None:
        dur = round(max(0.4, end - start - 0.10), 4)
        html = _hud_shell(comp_id, dur, styles, body, js, with_top_scrim=with_scrim)
        (comp_dir / f"{comp_id}.html").write_text(html, encoding="utf-8")
        huds.append({"id": comp_id, "src": f"compositions/{comp_id}.html", "start": round(start, 4), "duration": dur})

    # 1. Line 1: Top-center price slash badge ($200 -> $9) at top: 280px (text rect.top >= 302px inside Shorts safe zone)
    s, e = windows["s01"]
    d = max(0.4, e - s - 0.10)
    add_hud(
        "hud_s01_price_slash", s, e,
        ".hud { position: absolute; top: 280px; left: 120px; right: 200px; display: flex; justify-content: center; }\n"
        "    .badge { padding: 18px 28px; border-radius: 18px; background: rgba(9, 13, 22, 0.90); border: 4px solid #FACC15; "
        "display: flex; align-items: center; gap: 18px; box-shadow: 0 14px 32px rgba(0,0,0,0.65); }\n"
        "    .old-wrap { position: relative; font-size: 42px; font-weight: 900; color: #E2E8F0; }\n"
        "    .slash { position: absolute; left: -6px; right: -6px; top: 50%; height: 7px; background: #EF4444; transform: rotate(-14deg); border-radius: 4px; transform-origin: left center; }\n"
        "    .arrow { font-size: 40px; font-weight: 900; color: #FACC15; }\n"
        "    .new-p { font-size: 56px; font-weight: 900; color: #FACC15; text-shadow: 0 4px 0 #090D16; }",
        '<div class="hud"><div id="s01-card" class="badge">'
        '<div class="old-wrap">$200<div id="s01-slash" class="slash"></div></div>'
        '<div class="arrow">-></div><div id="s01-new" class="new-p">$9</div>'
        '</div></div>',
        f'tl.fromTo("#s01-card", {{ opacity: 0, scale: 0.85, y: -14 }}, {{ opacity: 1, scale: 1.0, y: 0, duration: 0.22, ease: "back.out(1.6)" }}, 0.02);\n'
        f'    tl.fromTo("#s01-slash", {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.24, ease: "power3.out" }}, 0.20);\n'
        f'    tl.fromTo("#s01-new", {{ scale: 0.7 }}, {{ scale: 1.12, duration: 0.20, ease: "back.out(2.0)" }}, 0.36);\n'
        f'    tl.to("#s01-new", {{ scale: 1.0, duration: 0.20 }}, 0.56);\n'
        f'    tl.to("#s01-card", {{ opacity: 0, duration: 0.09 }}, {max(0.25, d - 0.10):.3f});',
        with_scrim=False,
    )

    # 2. Line 2: Upper frosted counter (STOCK: 5 TIRES ticking 5->0 beside -$955) at top: 280px
    s, e = windows["s02"]
    d = max(0.4, e - s - 0.10)
    add_hud(
        "hud_s02_stock_bleed", s, e,
        ".hud { position: absolute; top: 280px; left: 120px; right: 200px; }\n"
        "    .card { padding: 18px 24px; border-radius: 18px; background: rgba(6, 12, 26, 0.88); backdrop-filter: blur(12px); "
        "border: 3px solid #FACC15; display: flex; justify-content: space-between; align-items: center; box-shadow: 0 14px 36px rgba(0,0,0,0.65); }\n"
        "    .k { font-size: 28px; font-weight: 800; color: #FEF08A; letter-spacing: 0.04em; }\n"
        "    .v { font-family: 'JetBrains Mono', monospace; font-size: 40px; font-weight: 900; color: #FFFFFF; }\n"
        "    .bleed { font-family: 'JetBrains Mono', monospace; font-size: 42px; font-weight: 900; color: #F87171; }",
        '<div class="hud"><div id="s02-card" class="card">'
        '<div><div class="k">STOCK: 5 TIRES</div><div id="s02-cnt" class="v">5 LEFT</div></div>'
        '<div id="s02-bleed" class="bleed">-$0</div>'
        '</div></div>',
        f'const cEl = document.getElementById("s02-cnt"); const bEl = document.getElementById("s02-bleed");\n'
        f'    const st = {{ remaining: 5, loss: 0 }};\n'
        f'    tl.fromTo("#s02-card", {{ opacity: 0, y: -12 }}, {{ opacity: 1, y: 0, duration: 0.20, ease: "power3.out" }}, 0.02);\n'
        f'    tl.to(st, {{ remaining: 0, loss: 955, duration: {max(0.8, d * 0.72):.3f}, ease: "power1.inOut", '
        f'onUpdate: () => {{ cEl.textContent = Math.max(0, Math.round(st.remaining)) + " LEFT"; bEl.textContent = "-$" + Math.round(st.loss); }} }}, 0.22);\n'
        f'    tl.to("#s02-card", {{ opacity: 0, duration: 0.09 }}, {max(0.25, d - 0.10):.3f});',
    )

    # 4. Line 4: Upper-left character tag BIG REX - MEGA-TIRE BOSS (top: 282px, left: 120px)
    s, e = windows["s04"]
    d = max(0.4, e - s - 0.10)
    add_hud(
        "hud_s04_big_rex", s, e,
        ".hud { position: absolute; top: 282px; left: 120px; right: 200px; }\n"
        "    .pill { display: inline-block; padding: 18px 24px; border-radius: 14px; background: rgba(15, 23, 42, 0.90); "
        "border: 3px solid #FACC15; font-size: 28px; font-weight: 900; color: #FACC15; letter-spacing: 0.04em; box-shadow: 0 12px 28px rgba(0,0,0,0.6); }",
        '<div class="hud"><div id="s04-pill" class="pill">BIG REX — MEGA-TIRE BOSS</div></div>',
        f'tl.fromTo("#s04-pill", {{ opacity: 0, x: -24 }}, {{ opacity: 1, x: 0, duration: 0.22, ease: "back.out(1.5)" }}, 0.03);\n'
        f'    tl.to("#s04-pill", {{ opacity: 0, duration: 0.09 }}, {max(0.25, d - 0.10):.3f});',
    )

    # 5-6. Lines 5-6: Bold upper stamp "FIVE-TIRE TIMMY" bouncing in mocking tilted font (top: 284px)
    s, e = windows["s05"]
    d = max(0.4, e - s - 0.10)
    add_hud(
        "hud_s05_nickname", s, e,
        ".hud { position: absolute; top: 284px; left: 120px; right: 200px; display: flex; justify-content: center; }\n"
        "    .stamp { padding: 18px 28px; border-radius: 14px; background: rgba(127, 29, 29, 0.92); border: 4px solid #FACC15; "
        "font-size: 38px; font-weight: 900; color: #FEF08A; transform: rotate(-2.5deg); box-shadow: 0 14px 30px rgba(0,0,0,0.65); text-align: center; }",
        '<div class="hud"><div id="s05-stamp" class="stamp">"FIVE-TIRE TIMMY"</div></div>',
        f'tl.fromTo("#s05-stamp", {{ opacity: 0, scale: 1.35, rotation: -6 }}, {{ opacity: 1, scale: 1.0, rotation: -2.5, duration: 0.26, ease: "back.out(2.0)" }}, 0.04);\n'
        f'    tl.to("#s05-stamp", {{ scale: 1.04, rotation: -1.5, duration: 0.45, yoyo: true, repeat: 3, ease: "sine.inOut" }}, 0.36);\n'
        f'    tl.to("#s05-stamp", {{ opacity: 0, duration: 0.09 }}, {max(0.25, d - 0.10):.3f});',
    )

    # 7. Line 7: Upper-left timer badge 8:10 AM - SOLD OUT with spinning clock icon (top: 282px, left: 120px)
    s, e = windows["s07"]
    d = max(0.4, e - s - 0.10)
    add_hud(
        "hud_s07_timer", s, e,
        ".hud { position: absolute; top: 282px; left: 120px; right: 200px; }\n"
        "    .pill { display: inline-flex; align-items: center; gap: 14px; padding: 18px 24px; border-radius: 16px; "
        "background: rgba(15, 23, 42, 0.90); border: 3px solid #EF4444; box-shadow: 0 12px 28px rgba(0,0,0,0.6); }\n"
        "    .txt { font-size: 30px; font-weight: 900; color: #FEF08A; }",
        '<div class="hud"><div id="s07-pill" class="pill">'
        '<svg width="40" height="40" viewBox="0 0 40 40" style="overflow: visible;"><circle cx="20" cy="20" r="17" fill="#1E293B" stroke="#FACC15" stroke-width="3"/>'
        '<line x1="20" y1="20" x2="20" y2="10" stroke="#FACC15" stroke-width="3" stroke-linecap="round"/>'
        '<line id="clk-hand" data-layout-allow-overflow x1="20" y1="20" x2="28" y2="20" stroke="#EF4444" stroke-width="3.5" stroke-linecap="round"/>'
        '<circle cx="20" cy="20" r="3" fill="#FACC15"/></svg>'
        '<span class="txt">8:10 AM — SOLD OUT</span>'
        '</div></div>',
        f'tl.fromTo("#s07-pill", {{ opacity: 0, y: -10 }}, {{ opacity: 1, y: 0, duration: 0.20, ease: "power3.out" }}, 0.02);\n'
        f'    tl.to("#clk-hand", {{ rotation: 360, transformOrigin: "20px 20px", duration: {max(0.6, d - 0.1):.3f}, ease: "none" }}, 0.05);\n'
        f'    tl.to("#s07-pill", {{ opacity: 0, duration: 0.09 }}, {max(0.25, d - 0.10):.3f});',
    )

    # 8. Line 8: Animated crowd counter +120 CUSTOMERS (top: 282px)
    s, e = windows["s08"]
    d = max(0.4, e - s - 0.10)
    add_hud(
        "hud_s08_crowd", s, e,
        ".hud { position: absolute; top: 282px; left: 120px; right: 200px; display: flex; justify-content: center; }\n"
        "    .card { padding: 18px 28px; border-radius: 16px; background: rgba(6, 78, 59, 0.92); border: 3px solid #4ADE80; "
        "font-family: 'JetBrains Mono', monospace; font-size: 36px; font-weight: 900; color: #ECFDF5; box-shadow: 0 12px 28px rgba(0,0,0,0.6); }",
        '<div class="hud"><div id="s08-card" class="card">+0 CUSTOMERS</div></div>',
        f'const el = document.getElementById("s08-card"); const st = {{ c: 0 }};\n'
        f'    tl.fromTo("#s08-card", {{ opacity: 0, scale: 0.9 }}, {{ opacity: 1, scale: 1, duration: 0.20 }}, 0.02);\n'
        f'    tl.to(st, {{ c: 120, duration: {max(0.8, d * 0.78):.3f}, ease: "power2.out", onUpdate: () => {{ el.textContent = "+" + Math.round(st.c) + " CUSTOMERS"; }} }}, 0.10);\n'
        f'    tl.to("#s08-card", {{ opacity: 0, duration: 0.09 }}, {max(0.25, d - 0.10):.3f});',
    )

    # 9. Line 9: Minimal green floating dollar sparkles over Rex (top: 285px, sparkles start >= 312px)
    s, e = windows["s09"]
    d = max(0.4, e - s - 0.10)
    add_hud(
        "hud_s09_sparkles", s, e,
        ".hud { position: absolute; top: 285px; left: 120px; right: 200px; height: 150px; }\n"
        "    .sp { position: absolute; font-family: 'JetBrains Mono', monospace; font-size: 36px; font-weight: 900; color: #4ADE80; text-shadow: 0 4px 0 #090D16; }",
        '<div class="hud">'
        '<div id="sp1" class="sp" style="left: 110px; top: 52px;">+$</div>'
        '<div id="sp2" class="sp" style="left: 260px; top: 38px;">+$$</div>'
        '<div id="sp3" class="sp" style="left: 420px; top: 56px;">+$</div>'
        '</div>',
        f'tl.fromTo(["#sp1","#sp2","#sp3"], {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: -12, duration: {max(0.6, d * 0.7):.3f}, stagger: 0.20, ease: "power1.out" }}, 0.08);\n'
        f'    tl.to(["#sp1","#sp2","#sp3"], {{ opacity: 0, duration: 0.12 }}, {max(0.25, d - 0.14):.3f});',
        with_scrim=False,
    )

    # 10. Line 10: Top-left ticking badge HOUR 1 + 40 PHONE RECEIPTS (top: 282px, left: 120px)
    s, e = windows["s10"]
    d = max(0.4, e - s - 0.10)
    add_hud(
        "hud_s10_hour1", s, e,
        ".hud { position: absolute; top: 282px; left: 120px; right: 200px; }\n"
        "    .card { padding: 18px 24px; border-radius: 16px; background: rgba(9, 13, 22, 0.90); backdrop-filter: blur(10px); "
        "border: 3px solid #EF4444; display: flex; justify-content: space-between; align-items: center; box-shadow: 0 12px 30px rgba(0,0,0,0.65); }\n"
        "    .hr { padding: 6px 14px; border-radius: 8px; background: #FACC15; color: #090D16; font-size: 28px; font-weight: 900; }\n"
        "    .cnt { font-family: 'JetBrains Mono', monospace; font-size: 32px; font-weight: 900; color: #FCA5A5; }",
        '<div class="hud"><div id="s10-card" class="card"><span class="hr">HOUR 1</span><span id="s10-cnt" class="cnt">1 PHONE RECEIPTS</span></div></div>',
        f'const el = document.getElementById("s10-cnt"); const st = {{ n: 1 }};\n'
        f'    tl.fromTo("#s10-card", {{ opacity: 0, x: -20 }}, {{ opacity: 1, x: 0, duration: 0.20 }}, 0.02);\n'
        f'    tl.to(st, {{ n: 40, duration: {max(0.8, d * 0.76):.3f}, ease: "power2.out", onUpdate: () => {{ el.textContent = Math.round(st.n) + " PHONE RECEIPTS"; }} }}, 0.12);\n'
        f'    tl.to("#s10-card", {{ opacity: 0, duration: 0.09 }}, {max(0.25, d - 0.10):.3f});',
    )

    # 11. Line 11: HOUR 2 + red bleed bar ticking -$48,000 -> -$112,000 (top: 282px)
    s, e = windows["s11"]
    d = max(0.4, e - s - 0.10)
    add_hud(
        "hud_s11_hour2", s, e,
        ".hud { position: absolute; top: 282px; left: 120px; right: 200px; }\n"
        "    .card { padding: 18px 22px; border-radius: 16px; background: rgba(9, 13, 22, 0.90); border: 3px solid #EF4444; box-shadow: 0 12px 30px rgba(0,0,0,0.65); }\n"
        "    .row { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }\n"
        "    .hr { padding: 4px 12px; border-radius: 8px; background: #F97316; color: #090D16; font-size: 28px; font-weight: 900; }\n"
        "    .val { font-family: 'JetBrains Mono', monospace; font-size: 36px; font-weight: 900; color: #F87171; }\n"
        "    .track { height: 18px; border-radius: 9px; background: #1E293B; overflow: hidden; }\n"
        "    .fill { width: 100%; height: 100%; background: linear-gradient(90deg, #F59E0B, #EF4444); transform-origin: left center; }",
        '<div class="hud"><div id="s11-card" class="card"><div class="row"><span class="hr">HOUR 2</span><span id="s11-val" class="val">-$48,000</span></div>'
        '<div class="track"><div id="s11-fill" class="fill"></div></div></div></div>',
        f'const el = document.getElementById("s11-val"); const st = {{ v: 48000 }};\n'
        f'    tl.fromTo("#s11-card", {{ opacity: 0, y: -10 }}, {{ opacity: 1, y: 0, duration: 0.20 }}, 0.02);\n'
        f'    tl.fromTo("#s11-fill", {{ scaleX: 0.38 }}, {{ scaleX: 0.88, duration: {max(0.8, d * 0.76):.3f}, ease: "power1.inOut" }}, 0.12);\n'
        f'    tl.to(st, {{ v: 112000, duration: {max(0.8, d * 0.76):.3f}, ease: "power1.inOut", onUpdate: () => {{ el.textContent = "-$" + Math.round(st.v).toLocaleString("en-US"); }} }}, 0.12);\n'
        f'    tl.to("#s11-card", {{ opacity: 0, duration: 0.09 }}, {max(0.25, d - 0.10):.3f});',
    )

    # 12. Line 12: Flashing red HOUR 3 + pulsing arrow pointing down toward billboard text (top: 282px)
    s, e = windows["s12"]
    d = max(0.4, e - s - 0.10)
    add_hud(
        "hud_s12_hour3", s, e,
        ".hud { position: absolute; top: 282px; left: 120px; right: 200px; display: flex; align-items: center; gap: 16px; }\n"
        "    .pill { padding: 18px 24px; border-radius: 14px; background: #991B1B; border: 3px solid #FEF08A; font-size: 32px; font-weight: 900; color: #FFFFFF; box-shadow: 0 12px 26px rgba(0,0,0,0.6); }\n"
        "    .arr { font-size: 40px; font-weight: 900; color: #FACC15; text-shadow: 0 4px 0 #090D16; }",
        '<div class="hud"><div id="s12-pill" class="pill">HOUR 3</div><div id="s12-arr" class="arr">⬇</div></div>',
        f'tl.fromTo("#s12-pill", {{ opacity: 0, scale: 0.85 }}, {{ opacity: 1, scale: 1, duration: 0.20 }}, 0.02);\n'
        f'    tl.to("#s12-pill", {{ backgroundColor: "#DC2626", duration: 0.28, yoyo: true, repeat: 5 }}, 0.24);\n'
        f'    tl.to("#s12-arr", {{ y: 12, duration: 0.28, yoyo: true, repeat: 5 }}, 0.24);\n'
        f'    tl.to(["#s12-pill","#s12-arr"], {{ opacity: 0, duration: 0.09 }}, {max(0.25, d - 0.10):.3f});',
    )

    # 13. Line 13: Floating red REC viewfinder corners (top: 284px to 624px, left: 120px, right: 200px)
    s, e = windows["s13"]
    d = max(0.4, e - s - 0.10)
    add_hud(
        "hud_s13_rec", s, e,
        ".vf { position: absolute; top: 284px; left: 120px; right: 200px; height: 340px; }\n"
        "    .c { position: absolute; width: 42px; height: 42px; border-color: #EF4444; border-style: solid; }\n"
        "    .tl { top: 0; left: 0; border-width: 6px 0 0 6px; } .tr { top: 0; right: 0; border-width: 6px 6px 0 0; }\n"
        "    .bl { bottom: 0; left: 0; border-width: 0 0 6px 6px; } .br { bottom: 0; right: 0; border-width: 0 6px 6px 0; }\n"
        "    .rec { position: absolute; top: 22px; left: 22px; display: flex; align-items: center; gap: 10px; font-family: 'JetBrains Mono', monospace; font-size: 30px; font-weight: 900; color: #EF4444; text-shadow: 0 3px 0 #090D16; }\n"
        "    .dot { width: 18px; height: 18px; border-radius: 50%; background: #EF4444; }",
        '<div id="s13-vf" class="vf"><div class="c tl"></div><div class="c tr"></div><div class="c bl"></div><div class="c br"></div>'
        '<div class="rec"><div id="s13-dot" class="dot"></div><span>REC</span></div></div>',
        f'tl.fromTo("#s13-vf", {{ opacity: 0, scale: 1.03 }}, {{ opacity: 1, scale: 1.0, duration: 0.18 }}, 0.02);\n'
        f'    tl.to("#s13-dot", {{ opacity: 0.2, duration: 0.26, yoyo: true, repeat: 8 }}, 0.10);\n'
        f'    tl.to("#s13-vf", {{ opacity: 0, duration: 0.09 }}, {max(0.25, d - 0.10):.3f});',
        with_scrim=False,
    )

    # 14. Line 14 (Hybrid Frosted Overlay): Frosted crimson glass HUD smashing onto screen: -$286,500 + 1,500 TIRES MATCHED
    s, e = windows["s14"]
    d = max(0.4, e - s - 0.10)
    add_hud(
        "hud_s14_climax_bleed", s, e,
        ".hud { position: absolute; top: 282px; left: 120px; right: 200px; }\n"
        "    .card { padding: 18px 26px; border-radius: 20px; background: rgba(127, 29, 29, 0.88); backdrop-filter: blur(12px); "
        "border: 4px solid #F87171; box-shadow: 0 18px 42px rgba(0,0,0,0.75); text-align: center; }\n"
        "    .big { font-family: 'JetBrains Mono', monospace; font-size: 54px; font-weight: 900; color: #FEF08A; text-shadow: 0 4px 0 #090D16; }\n"
        "    .sub { font-size: 28px; font-weight: 800; color: #FEE2E2; margin-top: 6px; letter-spacing: 0.04em; }",
        '<div class="hud"><div id="s14-card" class="card">'
        '<div id="s14-big" class="big">-$286,500</div>'
        '<div class="sub">1,500 TIRES MATCHED</div>'
        '</div></div>',
        f'tl.fromTo("#s14-card", {{ opacity: 0, scale: 1.35, y: -18 }}, {{ opacity: 1, scale: 1.0, y: 0, duration: 0.24, ease: "back.out(1.7)" }}, 0.02);\n'
        f'    tl.to("#s14-card", {{ x: -8, duration: 0.04, yoyo: true, repeat: 5 }}, 0.26);\n'
        f'    tl.to("#s14-card", {{ opacity: 0, duration: 0.09 }}, {max(0.25, d - 0.10):.3f});',
    )

    # 15. Line 15: Bold tilted crimson stamp CLOSED FOR GOOD (top: 285px, padded so tilted corner >= 292px)
    s, e = windows["s15"]
    d = max(0.4, e - s - 0.10)
    add_hud(
        "hud_s15_closed", s, e,
        ".hud { position: absolute; top: 285px; left: 120px; right: 200px; display: flex; justify-content: center; padding-top: 12px; }\n"
        "    .stamp { padding: 18px 28px; border-radius: 12px; background: rgba(15, 23, 42, 0.92); border: 5px solid #EF4444; "
        "font-size: 40px; font-weight: 900; color: #EF4444; transform: rotate(-2.5deg); letter-spacing: 0.04em; box-shadow: 0 14px 32px rgba(0,0,0,0.7); }",
        '<div class="hud"><div id="s15-stamp" class="stamp">CLOSED FOR GOOD</div></div>',
        f'tl.fromTo("#s15-stamp", {{ opacity: 0, scale: 1.35 }}, {{ opacity: 1, scale: 1.0, duration: 0.24, ease: "back.out(1.9)" }}, 0.06);\n'
        f'    tl.to("#s15-stamp", {{ opacity: 0, duration: 0.09 }}, {max(0.25, d - 0.10):.3f});',
    )

    # 17. Line 17: Curved physics force arrow badge labeled OWN WEIGHT (top: 284px)
    s, e = windows["s17"]
    d = max(0.4, e - s - 0.10)
    add_hud(
        "hud_s17_own_weight", s, e,
        ".hud { position: absolute; top: 284px; left: 120px; right: 200px; display: flex; justify-content: center; }\n"
        "    .pill { display: inline-flex; align-items: center; gap: 14px; padding: 18px 26px; border-radius: 16px; "
        "background: rgba(15, 23, 42, 0.88); border: 3px solid #FACC15; font-size: 32px; font-weight: 900; color: #FACC15; box-shadow: 0 12px 28px rgba(0,0,0,0.55); }",
        '<div class="hud"><div id="s17-pill" class="pill">'
        '<svg width="42" height="36" viewBox="0 0 42 36"><path d="M 6 26 Q 20 2 34 22" fill="none" stroke="#EF4444" stroke-width="5" stroke-linecap="round"/>'
        '<polygon points="37,26 25,22 33,14" fill="#EF4444"/></svg>'
        '<span>OWN WEIGHT</span>'
        '</div></div>',
        f'tl.fromTo("#s17-pill", {{ opacity: 0, y: -10 }}, {{ opacity: 1, y: 0, duration: 0.22 }}, 0.04);\n'
        f'    tl.to("#s17-pill", {{ opacity: 0, duration: 0.09 }}, {max(0.25, d - 0.10):.3f});',
        with_scrim=False,
    )

    # 18. Line 18 (Hybrid Frosted Overlay): Upper frosted gold-accented kinetic banner JUDO ECONOMICS (top: 284px)
    s, e = windows["s18"]
    d = max(0.4, e - s - 0.10)
    add_hud(
        "hud_s18_judo_title", s, e,
        ".hud { position: absolute; top: 284px; left: 120px; right: 200px; display: flex; justify-content: center; }\n"
        "    .banner { width: 100%; padding: 20px 28px; border-radius: 20px; background: rgba(6, 12, 26, 0.88); backdrop-filter: blur(12px); "
        "border: 3.5px solid #FACC15; text-align: center; box-shadow: 0 18px 40px rgba(0,0,0,0.7); }\n"
        "    .title { font-size: 46px; font-weight: 900; color: #FACC15; letter-spacing: 0.05em; text-shadow: 0 4px 0 #090D16; }",
        '<div class="hud"><div id="s18-ban" class="banner"><div class="title">JUDO ECONOMICS</div></div></div>',
        f'tl.fromTo("#s18-ban", {{ opacity: 0, scale: 0.88, y: -10 }}, {{ opacity: 1, scale: 1.0, y: 0, duration: 0.24, ease: "back.out(1.6)" }}, 0.03);\n'
        f'    tl.to("#s18-ban", {{ opacity: 0, duration: 0.09 }}, {max(0.25, d - 0.10):.3f});',
    )

    # 19. Line 19 (Hybrid Frosted Overlay): Frosted split-screen comparison bar chart (top: 282px..572px) over dimmed 3D silhouettes
    s, e = windows["s19"]
    d = max(0.4, e - s - 0.10)
    add_hud(
        "hud_s19_comparison_bars", s, e,
        ".scrim { position: absolute; inset: 0; background: rgba(4, 11, 22, 0.44); }\n"
        "    .hud { position: absolute; top: 282px; left: 120px; right: 200px; height: 290px; }\n"
        "    .card { height: 100%; padding: 18px 24px; border-radius: 20px; background: rgba(6, 12, 26, 0.86); backdrop-filter: blur(12px); "
        "border: 3px solid rgba(250, 204, 21, 0.82); box-shadow: 0 18px 44px rgba(0,0,0,0.72); display: flex; flex-direction: column; justify-content: space-between; }\n"
        "    .cols { flex: 1; display: flex; align-items: flex-end; justify-content: space-around; border-bottom: 3px solid #94A3B8; padding: 0 18px; }\n"
        "    .col { display: flex; flex-direction: column; align-items: center; width: 280px; }\n"
        "    .tag-tim { font-family: 'JetBrains Mono', monospace; font-size: 28px; font-weight: 900; color: #FACC15; margin-bottom: 6px; }\n"
        "    .tag-rex { font-family: 'JetBrains Mono', monospace; font-size: 28px; font-weight: 900; color: #F87171; margin-bottom: 6px; }\n"
        "    .bar-tim { width: 110px; height: 16px; background: #FACC15; border: 2px solid #FEF08A; transform-origin: bottom center; }\n"
        "    .bar-rex { width: 130px; height: 155px; background: linear-gradient(180deg, #EF4444, #991B1B); border: 2px solid #FECACA; transform-origin: bottom center; }\n"
        "    .labels { display: flex; justify-content: space-around; padding-top: 8px; }\n"
        "    .lbl { font-size: 28px; font-weight: 800; color: #F8FAFC; text-align: center; width: 290px; }",
        '<div class="scrim" data-layout-ignore></div>'
        '<div class="hud"><div id="s19-card" class="card">'
        '<div class="cols">'
        '<div class="col"><div class="tag-tim">-$955</div><div id="bar-tim" class="bar-tim"></div></div>'
        '<div class="col"><div class="tag-rex">-$286,500</div><div id="bar-rex" class="bar-rex"></div></div>'
        '</div>'
        '<div class="labels"><div class="lbl">TIM: 5 Tires</div><div class="lbl" style="color:#FCA5A5;">REX: 1,500 Tires</div></div>'
        '</div></div>',
        f'tl.fromTo("#s19-card", {{ opacity: 0, y: -12 }}, {{ opacity: 1, y: 0, duration: 0.22 }}, 0.02);\n'
        f'    tl.fromTo("#bar-tim", {{ scaleY: 0.1 }}, {{ scaleY: 1.0, duration: 0.35, ease: "back.out(1.6)" }}, 0.16);\n'
        f'    tl.fromTo("#bar-rex", {{ scaleY: 0.05 }}, {{ scaleY: 1.0, duration: 0.95, ease: "power2.out" }}, 0.32);\n'
        f'    tl.to("#s19-card", {{ opacity: 0, duration: 0.09 }}, {max(0.25, d - 0.10):.3f});',
        with_scrim=False,
    )

    # 20. Line 20: Top-center callback badge FIVE-TIRE TIMMY check (top: 282px)
    s, e = windows["s20"]
    d = max(0.4, e - s - 0.08)
    add_hud(
        "hud_s20_callback", s, e,
        ".hud { position: absolute; top: 282px; left: 120px; right: 200px; display: flex; justify-content: center; }\n"
        "    .pill { padding: 18px 28px; border-radius: 18px; background: rgba(6, 12, 26, 0.90); border: 4px solid #FACC15; "
        "font-size: 34px; font-weight: 900; color: #FACC15; box-shadow: 0 14px 32px rgba(0,0,0,0.65); letter-spacing: 0.04em; }",
        '<div class="hud"><div id="s20-pill" class="pill">FIVE-TIRE TIMMY ✓</div></div>',
        f'tl.fromTo("#s20-pill", {{ opacity: 0, scale: 0.85 }}, {{ opacity: 1, scale: 1.0, duration: 0.22, ease: "back.out(1.8)" }}, 0.02);\n'
        f'    tl.to("#s20-pill", {{ opacity: 0, duration: 0.08 }}, {max(0.22, d - 0.09):.3f});',
        with_scrim=False,
    )

    return huds


def build_scene_and_manifest() -> None:
    dirs = ensure_episode_dirs("ep03_five_tire_timmy")
    timing = json.loads((EP_DIR / "timing_plan.json").read_text(encoding="utf-8"))
    cuts = [float(c) for c in timing["cuts"]]
    story_dur = float(timing["story_dur"])
    total_dur = float(timing["total_dur"])

    shot_ids = [
        "s01", "s02", "s03", "s04", "s05", "s07", "s08", "s09", "s10",
        "s11", "s12", "s13", "s14", "s15", "s16", "s17", "s18", "s19", "s20",
    ]
    bounds = [0.0] + cuts + [story_dur]
    windows: dict[str, tuple[float, float]] = {
        sid: (bounds[i], bounds[i + 1]) for i, sid in enumerate(shot_ids)
    }

    # Build Lemo render job list (for the 5 Lemo 2D inserts)
    lemo_specs = [
        ("s02", "l02_stock_cutaway", "lemo_s02_stock_cutaway.mp4"),
        ("s08", "l08_street_stampede", "lemo_s08_street_stampede.mp4"),
        ("s11", "l11_city_gridlock", "lemo_s11_city_gridlock.mp4"),
        ("s17", "l17_judo_marble", "lemo_s17_judo_marble.mp4"),
        ("s18", "l18_judo_slowmo", "lemo_s18_judo_slowmo.mp4"),
    ]
    lemo_jobs = []
    for sid, scene_name, mp4_name in lemo_specs:
        s, e = windows[sid]
        clip_dur = round((e - s) + 0.32, 3)
        lemo_jobs.append({"shot_id": sid, "scene_dir": f"lemo_scenes/{scene_name}", "mp4": f"clips/{mp4_name}", "dur": clip_dur})
    (EP_DIR / "lemo_jobs.json").write_text(json.dumps(lemo_jobs, indent=2), encoding="utf-8")

    # Build Stage3DOnly scene.json for all 14 3D shots (with +0.30s buffer so <video> never freezes)
    def nf(sid: str) -> int:
        s, e = windows[sid]
        return max(36, int(math.ceil(((e - s) + 0.34) * FPS)))

    cursor = 0
    def next_range(sid: str) -> tuple[int, int]:
        nonlocal cursor
        n = nf(sid)
        sf, ef = cursor, cursor + n
        cursor = ef
        return sf, ef

    day_light = {"skyTop": "#0F2942", "skyBottom": "#38BDF8", "fogColor": "#1E293B", "fogDensity": 0.008, "moonVisible": False, "sunriseProgress": 0.42}
    warm_garage = {"skyTop": "#1E140E", "skyBottom": "#5C2D16", "fogColor": "#2D160B", "fogDensity": 0.008, "moonVisible": False, "sunriseProgress": 0.38}
    showroom_light = {"skyTop": "#0F172A", "skyBottom": "#334155", "fogColor": "#1E293B", "fogDensity": 0.006, "moonVisible": False, "sunriseProgress": 0.45}
    sunset_light = {"skyTop": "#1E1B4B", "skyBottom": "#F97316", "fogColor": "#451A03", "fogDensity": 0.010, "moonVisible": False, "sunriseProgress": 0.85}
    night_climax = {"skyTop": "#060B1E", "skyBottom": "#1E293B", "fogColor": "#090D16", "fogDensity": 0.012, "moonVisible": True, "sunriseProgress": 0.0}

    shots_3d = []

    # s01: Line 1 — Tim slaps $9 tag onto chunky rubber tire stack, blurred wrench parallax
    sf, ef = next_range("s01")
    shots_3d.append({
        "id": "shot-01-l01-tag-slap",
        "startFrame": sf, "endFrame": ef,
        "environment": "tim_garage_interior",
        "lighting": warm_garage,
        "camera": {
            "from": [-0.15, 1.56, 3.85], "to": [0.12, 1.48, 2.95],
            "lookAtFrom": [-0.02, 1.25, 0.16], "lookAtTo": [0.05, 1.22, 0.18],
            "fov": 46, "shakeIntensity": 0.02,
            "keyframes": [
                {"u": 0.0, "pos": [-0.15, 1.58, 3.88], "lookAt": [-0.02, 1.26, 0.16], "fov": 48},
                {"u": 0.38, "pos": [0.05, 1.50, 3.05], "lookAt": [0.02, 1.22, 0.18], "fov": 45, "spring": True},
                {"u": 1.0, "pos": [0.15, 1.48, 2.85], "lookAt": [0.06, 1.20, 0.18], "fov": 43},
            ],
        },
        "foregroundSlots": [{"kind": "wrench", "side": "left", "scale": 1.0}],
        "actors": [{
            "id": "tim-l01", "role": "tim_mechanic", "mood": "smug", "action": "slap_tag", "pose": "smirk",
            "startPos": [-0.46, 0.0, 0.16], "endPos": [-0.46, 0.0, 0.16], "rotationY": 0.32,
            "heldProp": "price_tag_9", "floorY": 0.0,
        }],
    })

    # s03: Line 3 — Tim deadbolts door & tapes yellow receipt on glass, spring zoom onto receipt edge
    sf, ef = next_range("s03")
    shots_3d.append({
        "id": "shot-03-l03-receipt-clue",
        "startFrame": sf, "endFrame": ef,
        "environment": "tim_garage_exterior",
        "lighting": day_light,
        "camera": {
            "from": [0.25, 1.62, 2.35], "to": [0.78, 1.68, 0.72],
            "lookAtFrom": [0.68, 1.48, -1.75], "lookAtTo": [1.05, 1.66, -1.92],
            "fov": 48, "shakeIntensity": 0.015,
            "keyframes": [
                {"u": 0.0, "pos": [0.22, 1.60, 2.42], "lookAt": [0.65, 1.46, -1.75], "fov": 49},
                {"u": 0.52, "pos": [0.58, 1.65, 1.32], "lookAt": [0.92, 1.58, -1.88], "fov": 46, "spring": True},
                {"u": 1.0, "pos": [0.85, 1.70, 0.58], "lookAt": [1.14, 1.70, -1.95], "fov": 43, "spring": True},
            ],
        },
        "foregroundSlots": [{"kind": "crate", "side": "left", "label": "SHOP", "scale": 0.85}],
        "actors": [{
            "id": "tim-l03", "role": "tim_mechanic", "mood": "thinking", "action": "tape_receipt", "pose": "eyebrow_squash",
            "startPos": [0.35, 0.16, -1.42], "endPos": [0.25, 0.16, -1.36], "rotationY": 0.22,
            "heldProp": "yellow_receipt", "floorY": 0.16,
        }],
    })

    # s04: Line 4 — Big Rex in gold-trimmed vest spits coffee laughing in Mega-Tire showroom
    sf, ef = next_range("s04")
    shots_3d.append({
        "id": "shot-04-l04-rex-spit",
        "startFrame": sf, "endFrame": ef,
        "environment": "mega_tire_showroom",
        "lighting": showroom_light,
        "camera": {
            "from": [-0.35, 1.62, 2.75], "to": [0.22, 1.58, 2.15],
            "lookAtFrom": [0.0, 1.38, 0.0], "lookAtTo": [0.0, 1.42, 0.0],
            "fov": 46, "shakeIntensity": 0.12,
            "keyframes": [
                {"u": 0.0, "pos": [-0.35, 1.62, 2.85], "lookAt": [0.0, 1.38, 0.0], "fov": 48},
                {"u": 0.45, "pos": [0.05, 1.55, 2.05], "lookAt": [0.0, 1.42, 0.0], "fov": 42, "spring": True},
                {"u": 1.0, "pos": [0.24, 1.60, 2.35], "lookAt": [0.0, 1.40, 0.0], "fov": 45, "roll": 0.04},
            ],
        },
        "foregroundSlots": [{"kind": "espresso_cup", "side": "right", "scale": 1.0}],
        "actors": [{
            "id": "rex-l04", "role": "big_rex", "mood": "celebrating", "action": "spit_coffee", "pose": "mocking_laugh",
            "talking": True, "startPos": [0.0, 0.0, 0.0], "endPos": [0.0, 0.0, 0.0], "rotationY": 0.05,
            "heldProp": "coffee_mug", "floorY": 0.0,
        }],
    })

    # s05: Lines 5-6 — Rex belly-laughs then points arrogantly across street, Dutch-tilt push
    sf, ef = next_range("s05")
    shots_3d.append({
        "id": "shot-05-l05-l06-rex-mockery",
        "startFrame": sf, "endFrame": ef,
        "environment": "mega_tire_showroom",
        "lighting": showroom_light,
        "camera": {
            "from": [0.25, 1.55, 2.65], "to": [-0.28, 1.62, 1.95],
            "lookAtFrom": [0.0, 1.36, 0.0], "lookAtTo": [-0.05, 1.42, -0.1],
            "fov": 46, "shakeIntensity": 0.04,
            "keyframes": [
                {"u": 0.0, "pos": [0.28, 1.55, 2.72], "lookAt": [0.0, 1.35, 0.0], "fov": 47, "roll": -0.05},
                {"u": 0.42, "pos": [-0.08, 1.52, 2.20], "lookAt": [0.0, 1.40, 0.0], "fov": 44, "roll": 0.06, "spring": True},
                {"u": 0.72, "pos": [-0.22, 1.60, 2.02], "lookAt": [-0.05, 1.42, -0.1], "fov": 42, "roll": -0.04, "spring": True},
                {"u": 1.0, "pos": [-0.32, 1.64, 1.88], "lookAt": [-0.08, 1.42, -0.1], "fov": 41, "roll": 0.03},
            ],
        },
        "foregroundSlots": [{"kind": "espresso_cup", "side": "left", "scale": 1.05}],
        "actors": [{
            "id": "rex-l05", "role": "big_rex", "mood": "celebrating", "action": "laugh_back",
            "poseBeats": [{"u": 0.0, "pose": "mocking_laugh", "mood": "celebrating"}, {"u": 0.56, "pose": "smirk", "mood": "smug"}],
            "poseBlendFrames": 8, "talking": True,
            "startPos": [0.0, 0.0, 0.0], "endPos": [0.0, 0.0, 0.0], "rotationY": -0.1, "floorY": 0.0,
        }],
    })

    # s07: Line 7 — Angry mob rattles Tim's locked gate while peering at yellow receipt
    sf, ef = next_range("s07")
    shots_3d.append({
        "id": "shot-07-l07-mob-gate",
        "startFrame": sf, "endFrame": ef,
        "environment": "tim_garage_exterior",
        "lighting": day_light,
        "camera": {
            "from": [1.35, 1.72, 1.85], "to": [0.45, 1.66, 2.05],
            "lookAtFrom": [-0.20, 1.42, -1.65], "lookAtTo": [0.25, 1.46, -1.80],
            "fov": 50, "shakeIntensity": 0.03,
            "keyframes": [
                {"u": 0.0, "pos": [1.35, 1.72, 1.85], "lookAt": [-0.20, 1.42, -1.65], "fov": 50},
                {"u": 0.55, "pos": [0.85, 1.68, 1.95], "lookAt": [0.02, 1.44, -1.75], "fov": 48, "spring": True},
                {"u": 1.0, "pos": [0.42, 1.66, 2.08], "lookAt": [0.25, 1.46, -1.82], "fov": 46},
            ],
        },
        "crowds": [{"id": "mob-drivers", "type": "angry_drivers", "count": 9, "origin": [-1.05, 0.16, -1.80], "spread": [2.4, 0.75], "facingY": 3.1}],
        "actors": [
            {"id": "drv-1", "role": "angry_driver", "mood": "angry", "action": "grip_railing", "pose": "furious_slam", "startPos": [-0.82, 0.16, -1.48], "endPos": [-0.82, 0.16, -1.48], "rotationY": 2.35, "floorY": 0.16},
            {"id": "drv-2", "role": "angry_driver", "mood": "thinking", "action": "talk_gesticulate", "pose": "eyebrow_squash", "startPos": [0.52, 0.16, -1.35], "endPos": [0.58, 0.16, -1.35], "rotationY": 1.95, "floorY": 0.16},
        ],
    })

    # s09: Line 9 — Split-depth: Rex rubs hands behind lowered golden register (right), Tim sits calmly in folding chair (left window)
    sf, ef = next_range("s09")
    shots_3d.append({
        "id": "shot-09-l09-split-depth",
        "startFrame": sf, "endFrame": ef,
        "environment": "mega_tire_showroom",
        "lighting": showroom_light,
        "camera": {
            "from": [0.18, 1.54, 2.75], "to": [-0.08, 1.50, 2.55],
            "lookAtFrom": [-0.05, 1.28, -0.9], "lookAtTo": [-0.22, 1.24, -2.5],
            "fov": 48, "shakeIntensity": 0.015,
            "keyframes": [
                {"u": 0.0, "pos": [0.18, 1.54, 2.75], "lookAt": [-0.05, 1.28, -0.9], "fov": 48},
                {"u": 0.50, "pos": [0.05, 1.52, 2.65], "lookAt": [-0.14, 1.26, -1.7], "fov": 47, "spring": True},
                {"u": 1.0, "pos": [-0.08, 1.50, 2.55], "lookAt": [-0.22, 1.24, -2.5], "fov": 46},
            ],
        },
        "actors": [
            {"id": "rex-l09", "role": "big_rex", "mood": "smug", "action": "rub_hands", "pose": "smirk", "startPos": [0.34, 0.0, -0.35], "endPos": [0.34, 0.0, -0.35], "rotationY": -0.22, "floorY": 0.0},
            {"id": "tim-l09", "role": "tim_mechanic", "mood": "smug", "action": "sip_coffee_toast", "pose": "smirk", "startPos": [-1.38, 0.16, -6.05], "endPos": [-1.38, 0.16, -6.05], "rotationY": 0.22, "heldProp": "coffee_mug", "floorY": 0.16},
        ],
    })

    # s10: Line 10 — Wall of hands thrusts glowing receipt phones inches below Rex's face (face completely clear!)
    sf, ef = next_range("s10")
    shots_3d.append({
        "id": "shot-10-l10-phones-counter",
        "startFrame": sf, "endFrame": ef,
        "environment": "mega_tire_showroom",
        "lighting": showroom_light,
        "camera": {
            "from": [-0.35, 1.54, 2.85], "to": [0.12, 1.52, 2.15],
            "lookAtFrom": [0.0, 1.34, -0.25], "lookAtTo": [0.0, 1.38, -0.28],
            "fov": 48, "shakeIntensity": 0.05,
            "keyframes": [
                {"u": 0.0, "pos": [-0.35, 1.54, 2.85], "lookAt": [0.0, 1.34, -0.25], "fov": 48},
                {"u": 0.48, "pos": [-0.02, 1.52, 2.38], "lookAt": [0.0, 1.36, -0.28], "fov": 46, "spring": True},
                {"u": 1.0, "pos": [0.14, 1.54, 2.12], "lookAt": [0.0, 1.38, -0.28], "fov": 44},
            ],
        },
        "foregroundSlots": [{"kind": "smartphones", "side": "center", "scale": 0.90}],
        "actors": [
            {
                "id": "rex-l10", "role": "big_rex", "mood": "shocked", "action": "glare_desk",
                "poseBeats": [{"u": 0.0, "pose": "eyebrow_squash", "mood": "thinking"}, {"u": 0.40, "pose": "sweat_panic", "mood": "shocked"}],
                "poseBlendFrames": 8, "startPos": [0.0, 0.0, -0.32], "endPos": [0.0, 0.0, -0.32], "rotationY": 0.0, "floorY": 0.0,
            },
            {"id": "drv-l10-a", "role": "angry_driver", "mood": "angry", "action": "thrust_phone", "startPos": [-0.95, 0.0, 0.78], "endPos": [-0.88, 0.0, 0.68], "rotationY": 2.65, "heldProp": "smartphone", "floorY": 0.0},
            {"id": "drv-l10-b", "role": "angry_driver", "mood": "angry", "action": "thrust_phone", "startPos": [0.95, 0.0, 0.78], "endPos": [0.88, 0.0, 0.68], "rotationY": -2.65, "heldProp": "smartphone", "floorY": 0.0},
        ],
    })

    # s12: Line 12 — Rex on rooftop 3/4 view sweating & prying crowbar behind neon billboard (face crystal clear!)
    sf, ef = next_range("s12")
    shots_3d.append({
        "id": "shot-12-l12-rooftop-crowbar",
        "startFrame": sf, "endFrame": ef,
        "environment": "mega_tire_rooftop",
        "lighting": day_light,
        "camera": {
            "from": [-0.35, 1.92, 3.95], "to": [0.15, 1.96, 3.10],
            "lookAtFrom": [0.15, 1.88, -1.25], "lookAtTo": [0.18, 1.94, -1.30],
            "fov": 50, "shakeIntensity": 0.12,
            "keyframes": [
                {"u": 0.0, "pos": [-0.35, 1.92, 3.95], "lookAt": [0.15, 1.88, -1.25], "fov": 50},
                {"u": 0.50, "pos": [0.02, 1.95, 3.35], "lookAt": [0.18, 1.92, -1.28], "fov": 48, "spring": True},
                {"u": 1.0, "pos": [0.15, 1.96, 3.05], "lookAt": [0.18, 1.94, -1.32], "fov": 46, "roll": -0.04},
            ],
        },
        "actors": [{
            "id": "rex-l12", "role": "big_rex", "mood": "angry", "action": "pry_billboard", "pose": "sweat_panic",
            "startPos": [0.65, 0.0, -0.38], "endPos": [0.65, 0.0, -0.38], "rotationY": -0.65,
            "heldProp": "crowbar", "floorY": 0.0,
        }],
    })

    # s13: Line 13 — Reverse low-angle: Rex freezes jaw_drop clinging to ladder as lower-arc smartphones flash!
    sf, ef = next_range("s13")
    shots_3d.append({
        "id": "shot-13-l13-phones-trap",
        "startFrame": sf, "endFrame": ef,
        "environment": "mega_tire_rooftop",
        "lighting": night_climax,
        "camera": {
            "from": [-0.32, 0.96, 3.45], "to": [0.15, 1.16, 2.72],
            "lookAtFrom": [0.10, 1.54, -0.20], "lookAtTo": [0.16, 1.60, -0.20],
            "fov": 52, "shakeIntensity": 0.06,
            "keyframes": [
                {"u": 0.0, "pos": [-0.32, 0.96, 3.48], "lookAt": [0.10, 1.54, -0.20], "fov": 52},
                {"u": 0.42, "pos": [-0.02, 1.08, 2.98], "lookAt": [0.14, 1.58, -0.20], "fov": 50, "spring": True},
                {"u": 0.75, "pos": [0.10, 1.14, 2.78], "lookAt": [0.16, 1.60, -0.20], "fov": 48, "spring": True},
                {"u": 1.0, "pos": [0.16, 1.16, 2.68], "lookAt": [0.16, 1.62, -0.20], "fov": 47},
            ],
        },
        "foregroundSlots": [{"kind": "smartphones", "side": "center", "scale": 0.95}],
        "actors": [{
            "id": "rex-l13", "role": "big_rex", "mood": "shocked", "action": "panic_flail", "pose": "jaw_drop",
            "talking": True, "startPos": [0.22, 0.45, 0.15], "endPos": [0.22, 0.45, 0.15], "rotationY": -0.15,
            "floorY": 0.45,
        }],
    })

    # s14: Line 14 — Hard snap-cut climax: Rex's golden register explodes in red sparks & smoke beside horrified Rex!
    sf, ef = next_range("s14")
    shots_3d.append({
        "id": "shot-14-l14-register-explode",
        "startFrame": sf, "endFrame": ef,
        "environment": "mega_tire_showroom",
        "lighting": night_climax,
        "camera": {
            "from": [0.18, 1.58, 3.05], "to": [-0.20, 1.65, 2.42],
            "lookAtFrom": [0.08, 1.30, -0.15], "lookAtTo": [0.05, 1.34, -0.18],
            "fov": 48, "shakeIntensity": 0.22,
            "keyframes": [
                {"u": 0.0, "pos": [0.20, 1.56, 3.12], "lookAt": [0.08, 1.30, -0.15], "fov": 50},
                {"u": 0.35, "pos": [-0.08, 1.62, 2.58], "lookAt": [0.06, 1.33, -0.18], "fov": 46, "spring": True},
                {"u": 1.0, "pos": [-0.22, 1.65, 2.38], "lookAt": [0.05, 1.35, -0.18], "fov": 44},
            ],
        },
        "actors": [{
            "id": "rex-l14", "role": "big_rex", "mood": "shocked", "action": "panic_flail", "pose": "jaw_drop",
            "startPos": [0.32, 0.0, -0.45], "endPos": [0.36, 0.0, -0.58], "rotationY": -0.12, "floorY": 0.0,
        }],
    })

    # s15: Line 15 — Wide pull-back: Giant corrugated steel shutters slam down while Rex slumps on curb
    sf, ef = next_range("s15")
    shots_3d.append({
        "id": "shot-15-l15-shutters-slam",
        "startFrame": sf, "endFrame": ef,
        "environment": "mega_tire_shuttered",
        "lighting": sunset_light,
        "camera": {
            "from": [0.15, 1.85, 3.55], "to": [-0.25, 2.25, 5.15],
            "lookAtFrom": [0.0, 1.72, -1.6], "lookAtTo": [0.0, 1.92, -1.8],
            "fov": 54, "shakeIntensity": 0.16,
            "keyframes": [
                {"u": 0.0, "pos": [0.18, 1.82, 3.45], "lookAt": [0.0, 1.68, -1.5], "fov": 52},
                {"u": 0.45, "pos": [-0.08, 2.08, 4.45], "lookAt": [0.0, 1.82, -1.7], "fov": 54, "spring": True},
                {"u": 1.0, "pos": [-0.28, 2.28, 5.18], "lookAt": [0.0, 1.92, -1.8], "fov": 55},
            ],
        },
        "actors": [{
            "id": "rex-l15", "role": "big_rex", "mood": "shocked", "action": "crouch_freeze", "pose": "jaw_drop",
            "startPos": [-0.72, 0.08, -0.25], "endPos": [-0.72, 0.08, -0.25], "rotationY": 0.28, "floorY": 0.08,
        }],
    })

    # s16: Line 16 — Tim leaning against his tiny garage raising coffee mug toward Rex at sunset (cool smirk!)
    sf, ef = next_range("s16")
    shots_3d.append({
        "id": "shot-16-l16-tim-toast",
        "startFrame": sf, "endFrame": ef,
        "environment": "tim_garage_exterior",
        "lighting": sunset_light,
        "camera": {
            "from": [-0.45, 1.52, 2.65], "to": [0.15, 1.48, 2.15],
            "lookAtFrom": [0.05, 1.32, -0.45], "lookAtTo": [0.08, 1.35, -0.45],
            "fov": 48, "shakeIntensity": 0.015,
            "keyframes": [
                {"u": 0.0, "pos": [-0.48, 1.54, 2.72], "lookAt": [0.05, 1.32, -0.45], "fov": 49},
                {"u": 0.50, "pos": [-0.06, 1.50, 2.35], "lookAt": [0.08, 1.34, -0.45], "fov": 46, "spring": True},
                {"u": 1.0, "pos": [0.18, 1.48, 2.12], "lookAt": [0.08, 1.35, -0.45], "fov": 44},
            ],
        },
        "foregroundSlots": [{"kind": "steering_wheel", "side": "left", "scale": 1.0}],
        "actors": [{
            "id": "tim-l16", "role": "tim_mechanic", "mood": "smug", "action": "sip_coffee_toast", "pose": "smirk",
            "talking": False, "startPos": [0.05, 0.16, -0.45], "endPos": [0.05, 0.16, -0.45], "rotationY": -0.12,
            "heldProp": "coffee_mug", "floorY": 0.16,
        }],
    })

    # s19: Line 19 — Dimmed 3D silhouettes of Tim's tiny shed vs Rex's smoking warehouse (brisk kinetic arc + glowing sunset sky!)
    sf, ef = next_range("s19")
    shots_3d.append({
        "id": "shot-19-l19-silhouettes",
        "startFrame": sf, "endFrame": ef,
        "environment": "tim_vs_rex_silhouettes",
        "lighting": sunset_light,
        "camera": {
            "from": [-1.25, 2.15, 5.85], "to": [1.25, 2.42, 4.45],
            "lookAtFrom": [0.0, 1.55, -2.4], "lookAtTo": [0.0, 1.72, -2.7],
            "fov": 52, "shakeIntensity": 0.02,
            "keyframes": [
                {"u": 0.0, "pos": [-1.25, 2.15, 5.85], "lookAt": [0.0, 1.55, -2.4], "fov": 53, "roll": -0.02},
                {"u": 0.52, "pos": [0.05, 2.28, 5.15], "lookAt": [0.0, 1.64, -2.55], "fov": 51, "spring": True, "roll": 0.01},
                {"u": 1.0, "pos": [1.25, 2.42, 4.45], "lookAt": [0.0, 1.72, -2.7], "fov": 49, "roll": 0.02},
            ],
        },
        "actors": [],
    })

    # s20: Line 20 — Tight hero close-up: Tim flips $9 tag beside stack, winks into thumbnail match!
    sf, ef = next_range("s20")
    shots_3d.append({
        "id": "shot-20-l20-callback-wink",
        "startFrame": sf, "endFrame": ef,
        "environment": "tim_garage_interior",
        "lighting": warm_garage,
        "camera": {
            "from": [-0.22, 1.52, 2.95], "to": [0.05, 1.55, 2.12],
            "lookAtFrom": [-0.12, 1.38, 0.16], "lookAtTo": [-0.14, 1.42, 0.18],
            "fov": 46, "shakeIntensity": 0.015,
            "keyframes": [
                {"u": 0.0, "pos": [-0.24, 1.52, 3.02], "lookAt": [-0.12, 1.38, 0.16], "fov": 47},
                {"u": 0.50, "pos": [-0.04, 1.54, 2.42], "lookAt": [-0.14, 1.40, 0.18], "fov": 44, "spring": True},
                {"u": 1.0, "pos": [0.06, 1.55, 2.08], "lookAt": [-0.14, 1.42, 0.18], "fov": 42},
            ],
        },
        "actors": [{
            "id": "tim-l20", "role": "tim_mechanic", "mood": "smug", "action": "flip_tag",
            "poseBeats": [{"u": 0.0, "pose": "smirk", "mood": "smug"}, {"u": 0.42, "pose": "smirk", "mood": "wink"}],
            "poseBlendFrames": 6, "startPos": [-0.42, 0.0, 0.15], "endPos": [-0.42, 0.0, 0.15], "rotationY": 0.18,
            "heldProp": "price_tag_9", "floorY": 0.0,
        }],
    })

    scene = {
        "fps": 30,
        "width": 1080,
        "height": 1920,
        "bgmTrack": "upbeat_lofi.wav",
        "bgmVolume": 0.0,
        "appendThumbnailFrames": False,
        "shots": shots_3d,
    }
    scene_path = EP_DIR / "scene.json"
    scene_path.write_text(json.dumps(scene, indent=2), encoding="utf-8")
    subprocess.run([sys.executable, str(V2_ROOT / "scripts" / "validate_scene_v2.py"), "--scene", str(scene_path)], check=True)

    # Map shot_id -> Stage3D clip filename (matching export_v1_3d_clips.py naming: v1_shot{idx:02d}_{sid}.mp4)
    clip_map: dict[str, str] = {}
    for idx, sh in enumerate(shots_3d, start=1):
        # Extract sXX prefix from shot-XX-lXX-...
        parts = sh["id"].split("-")
        s_num = parts[1]
        clip_map[f"s{s_num}"] = f"clips/v1_shot{idx:02d}_{sh['id']}.mp4"
    for lj in lemo_jobs:
        clip_map[lj["shot_id"]] = lj["mp4"]

    transitions = [
        "whip-right", "whip-left", "whip-right", "crash-zoom-in",
        "whip-left", "whip-down", "whip-right", "whip-left",
        "whip-up", "whip-down", "crash-zoom-in", "crash-zoom-in",
        "whip-pull-back", "whip-right", "whip-right", "crash-zoom-in",
        "whip-left", "whip-right",
    ]

    manifest_shots = []
    for i, sid in enumerate(shot_ids):
        s, e = windows[sid]
        if i == 0:
            v_start = 0.0
            v_dur = round((e - s) + 0.12, 4)
            manifest_shots.append({
                "id": sid,
                "src": clip_map[sid],
                "start": v_start,
                "duration": v_dur,
                "playbackRate": 1.0,
            })
        else:
            v_start = round(max(0.0, s - 0.08), 4)
            post = 0.12
            v_dur = round((e - v_start) + post, 4)
            manifest_shots.append({
                "id": sid,
                "src": clip_map[sid],
                "start": v_start,
                "duration": v_dur,
                "playbackRate": 1.0,
                "transitionIn": transitions[i - 1],
                "cutAt": round(s, 4),
            })

    huds = write_all_huds(dirs["compositions"], windows)
    audio_manifest = {
        "voice_rel": "audio/voice.wav",
        "voice_dur": float(timing["story_dur"]),
        "bgm_rel": "audio/bed_bgm.wav",
        "sfx": timing["sfx"],
    }

    manifest = {
        "slug": "ep03_five_tire_timmy",
        "total_dur": total_dur,
        "story_dur": story_dur,
        "has_thumbnail": True,
        "cuts": cuts,
        "dropout_start": timing["dropout_start"],
        "dropout_end": timing["dropout_end"],
        "shots": manifest_shots,
        "huds": huds,
        "audio": audio_manifest,
    }
    (EP_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # Assemble HyperFrames index.html directly (preserving our bespoke custom HUD HTMLs!)
    idx_path = build_episode_index_html(
        slug="ep03_five_tire_timmy",
        total_dur=total_dur,
        shots=manifest_shots,
        audio_manifest=audio_manifest,
        out_path=EP_DIR / "index.html",
        hud_tracks=huds,
        captions_src="compositions/captions.html",
        captions_dur=story_dur,
        thumbnail_rel_src="assets/thumbnail.png",
        transitions_script_rel="lib/transitions.js",
    )
    # Prevent 1-frame rounding gap at story_dur (1874/30 = 62.46667 < 62.46670) before thumbnail opens
    idx_txt = idx_path.read_text(encoding="utf-8")
    idx_txt = idx_txt.replace(
        f'data-start="{story_dur:.5f}" data-duration="{THUMB_TAIL_SEC + 0.001:.4f}"',
        f'data-start="{story_dur - 0.001:.5f}" data-duration="{THUMB_TAIL_SEC + 0.003:.4f}"',
    )
    idx_path.write_text(idx_txt, encoding="utf-8")
    print(f"[EP03 BUILT] scene={len(shots_3d)} 3D shots, lemo={len(lemo_jobs)} inserts, huds={len(huds)}, index={idx_path}")


def compact_captions_html(cap_path: Path) -> None:
    """Compact repeated single-line divs/tl statements into grouped lines (<300 lines) while keeping regex parity."""
    raw_lines = cap_path.read_text(encoding="utf-8").splitlines()
    out: list[str] = []
    div_buf: list[str] = []
    tl_buf: list[str] = []
    for ln in raw_lines:
        s = ln.strip()
        if s.startswith('<div id="cap-g-'):
            div_buf.append(s)
            if len(div_buf) >= 4:
                out.append("    " + " ".join(div_buf))
                div_buf = []
        else:
            if div_buf:
                out.append("    " + " ".join(div_buf))
                div_buf = []
            if s.startswith("tl."):
                tl_buf.append(s)
                if len(tl_buf) >= 6:
                    out.append("    " + " ".join(tl_buf))
                    tl_buf = []
            else:
                if tl_buf:
                    out.append("    " + " ".join(tl_buf))
                    tl_buf = []
                out.append(ln)
    if div_buf:
        out.append("    " + " ".join(div_buf))
    if tl_buf:
        out.append("    " + " ".join(tl_buf))
    cap_path.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build_scene_and_manifest()
    compact_captions_html(EP_DIR / "compositions" / "captions.html")
