/**
 * Caperbox Engine v3 — Tier 2 2.5D Parallax Rig + Micro-VFX Overlays.
 * Ensures continuous motion across every 1.0s window (zero static holds > 1.0s).
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.V3Parallax25D = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  function applyParallaxMotion(tl, targetSel, startSec, durationSec, motionSpec) {
    const spec = typeof motionSpec === "string" ? { kind: motionSpec } : (motionSpec || {});
    const kind = spec.kind || "spring_push_in";
    const t0 = Math.max(0, Number(startSec) || 0);
    const dur = Math.max(0.4, Number(durationSec) || 2.0);
    const springDur = Math.min(0.95, dur * 0.42);
    const driftDur = Math.max(0.1, dur - springDur);
    const durFactor = Math.max(1.0, dur / 2.4);

    if (kind === "spring_pull_back") {
      tl.fromTo(
        targetSel,
        { scale: 1.38, x: -40, y: 28, rotation: 0.8 },
        { scale: 1.22, x: 10, y: 0, rotation: -0.35, duration: springDur, ease: "power2.out" },
        t0
      );
      tl.to(
        targetSel,
        { scale: 1.04, x: Math.round(58 * durFactor), y: Math.round(-36 * durFactor), rotation: -1.35, duration: driftDur, ease: "none" },
        t0 + springDur
      );
      return;
    }

    if (kind === "dolly_left" || kind === "dolly_right") {
      const sign = kind === "dolly_left" ? 1 : -1;
      tl.fromTo(
        targetSel,
        { scale: 1.18, x: sign * 78, y: -18, rotation: sign * 0.75 },
        { scale: 1.24, x: 0, y: 6, rotation: 0, duration: springDur, ease: "power2.out" },
        t0
      );
      tl.to(
        targetSel,
        { scale: 1.32, x: Math.round(-sign * 84 * durFactor), y: Math.round(24 * durFactor), rotation: -sign * 0.95, duration: driftDur, ease: "none" },
        t0 + springDur
      );
      return;
    }

    if (kind === "impact_shake") {
      tl.fromTo(
        targetSel,
        { scale: 1.18, x: 0, y: 0, rotation: 0 },
        { scale: 1.26, x: -24, y: 16, rotation: -1.4, duration: 0.08, ease: "power2.out" },
        t0
      );
      tl.to(targetSel, { x: 22, y: -14, rotation: 1.2, duration: 0.08 }, t0 + 0.08);
      tl.to(targetSel, { x: -14, y: 10, rotation: -0.7, duration: 0.08 }, t0 + 0.16);
      tl.to(targetSel, { x: 10, y: -8, rotation: 0.4, duration: 0.08 }, t0 + 0.24);
      tl.to(targetSel, { scale: 1.36, x: Math.round(42 * durFactor), y: Math.round(-28 * durFactor), rotation: 0.85, duration: Math.max(0.2, dur - 0.32), ease: "none" }, t0 + 0.32);
      return;
    }

    if (kind === "spring_push_impact") {
      const shakeAt = t0 + Math.min(0.45, dur * 0.22);
      tl.fromTo(
        targetSel,
        { scale: 1.05, x: 26, y: 20, rotation: -0.7 },
        { scale: 1.20, x: -8, y: -6, rotation: 0.3, duration: Math.max(0.18, shakeAt - t0), ease: "back.out(1.1)" },
        t0
      );
      tl.to(targetSel, { scale: 1.26, x: -22, y: 16, rotation: -1.5, duration: 0.07 }, shakeAt);
      tl.to(targetSel, { x: 20, y: -14, rotation: 1.3, duration: 0.07 }, shakeAt + 0.07);
      tl.to(targetSel, { x: -12, y: 8, rotation: -0.6, duration: 0.07 }, shakeAt + 0.14);
      tl.to(
        targetSel,
        { scale: Math.min(1.42, 1.34 + 0.05 * durFactor), x: Math.round(-44 * durFactor), y: Math.round(-32 * durFactor), rotation: 1.1, duration: Math.max(0.2, t0 + dur - (shakeAt + 0.21)), ease: "none" },
        shakeAt + 0.21
      );
      return;
    }

    // Default: spring_push_in (1s spring surge + energetic continuous dolly push)
    tl.fromTo(
      targetSel,
      { scale: 1.06, x: 32, y: 26, rotation: -0.8 },
      { scale: 1.22, x: -12, y: -10, rotation: 0.4, duration: springDur, ease: "back.out(1.02)" },
      t0
    );
    tl.to(
      targetSel,
      { scale: Math.min(1.44, 1.36 + 0.05 * durFactor), x: Math.round(-58 * durFactor), y: Math.round(-42 * durFactor), rotation: 1.35, duration: driftDur, ease: "none" },
      t0 + springDur
    );
  }

  function _svgSweat() {
    return (
      '<svg width="110" height="140" viewBox="0 0 110 140" xmlns="http://www.w3.org/2000/svg">' +
      '<path d="M55 12 C55 12 22 62 22 86 C22 106 37 122 55 122 C73 122 88 106 88 86 C88 62 55 12 55 12 Z" ' +
      'fill="#38BDF8" stroke="#090D16" stroke-width="6"/>' +
      '<ellipse cx="42" cy="78" rx="7" ry="16" fill="#E0F2FE" transform="rotate(-14 42 78)"/>' +
      "</svg>"
    );
  }

  function _svgSteam() {
    return (
      '<svg width="160" height="220" viewBox="0 0 160 220" xmlns="http://www.w3.org/2000/svg">' +
      '<path d="M48 195 C30 155, 72 130, 50 90 C34 60, 66 36, 52 14" fill="none" stroke="rgba(248,250,252,0.72)" stroke-width="10" stroke-linecap="round"/>' +
      '<path d="M104 202 C86 160, 126 135, 106 94 C90 62, 118 38, 108 18" fill="none" stroke="rgba(254,240,138,0.58)" stroke-width="8" stroke-linecap="round"/>' +
      "</svg>"
    );
  }

  function _svgSparkle() {
    return (
      '<svg width="104" height="104" viewBox="0 0 104 104" xmlns="http://www.w3.org/2000/svg">' +
      '<path d="M52 4 L63 41 L100 52 L63 63 L52 100 L41 63 L4 52 L41 41 Z" fill="#FACC15" stroke="#090D16" stroke-width="5"/>' +
      "</svg>"
    );
  }

  function mountMicroVfx(tl, containerEl, shotStart, shotDur, vfxList) {
    if (!containerEl || !Array.isArray(vfxList) || vfxList.length === 0) return;

    vfxList.forEach((vfx) => {
      const type = vfx.type || "sweat_beads";
      const t0 = shotStart + Number(vfx.offset || 0.25);
      const tEnd = Math.min(shotStart + shotDur - 0.04, t0 + Number(vfx.duration || (shotDur - 0.3)));

      const el = document.createElement("div");
      el.className = "v3-micro-vfx";
      el.setAttribute("data-layout-ignore", "");
      el.style.position = "absolute";
      el.style.pointerEvents = "none";
      el.style.zIndex = "18";
      el.style.visibility = "hidden";

      if (type === "camera_flash") {
        el.style.inset = "0";
        el.style.background = "#FFFFFF";
        el.style.opacity = "0";
        containerEl.appendChild(el);
        tl.set(el, { visibility: "visible", opacity: 0.78 }, t0);
        tl.to(el, { opacity: 0, duration: 0.22, ease: "power2.out" }, t0 + 0.02);
        tl.set(el, { visibility: "hidden", opacity: 0 }, t0 + 0.26);
        return;
      }

      if (type === "rec_viewfinder") {
        el.style.inset = "290px 140px 710px 140px";
        el.style.border = "4px solid rgba(239, 68, 68, 0.72)";
        el.style.borderRadius = "18px";
        el.innerHTML =
          '<div style="position:absolute;top:18px;left:22px;display:flex;align-items:center;gap:10px;font-family:monospace;font-size:28px;font-weight:900;color:#EF4444;text-shadow:0 2px 6px #000;">' +
          '<span class="rec-dot" style="width:18px;height:18px;border-radius:50%;background:#EF4444;display:inline-block;"></span>REC</div>';
        containerEl.appendChild(el);
        tl.set(el, { visibility: "visible", opacity: 1 }, shotStart + 0.05);
        const dot = el.querySelector(".rec-dot");
        for (let b = shotStart + 0.2; b < shotStart + shotDur - 0.1; b += 0.45) {
          tl.set(dot, { opacity: 0.2 }, b);
          tl.set(dot, { opacity: 1.0 }, b + 0.2);
        }
        tl.set(el, { visibility: "hidden" }, shotStart + shotDur - 0.03);
        return;
      }

      const xPx = Number(vfx.x != null ? vfx.x : 720);
      const yPx = Number(vfx.y != null ? vfx.y : 680);
      el.style.left = `${xPx}px`;
      el.style.top = `${yPx}px`;

      if (type === "coffee_steam") {
        el.innerHTML = _svgSteam();
        containerEl.appendChild(el);
        tl.set(el, { visibility: "visible", opacity: 0.85 }, shotStart + 0.02);
        tl.fromTo(
          el,
          { y: 24, scale: 0.92, opacity: 0.3 },
          { y: -42, scale: 1.12, opacity: 0.88, duration: Math.max(0.4, shotDur - 0.15), ease: "sine.inOut" },
          shotStart + 0.02
        );
        tl.set(el, { visibility: "hidden" }, shotStart + shotDur - 0.02);
        return;
      }

      if (type === "sparkle_pop") {
        el.innerHTML = _svgSparkle();
        containerEl.appendChild(el);
        tl.set(el, { visibility: "visible", opacity: 1 }, t0);
        tl.fromTo(
          el,
          { scale: 0.2, rotation: -35 },
          { scale: 1.08, rotation: 15, duration: 0.32, ease: "back.out(2.2)" },
          t0
        );
        tl.to(el, { scale: 0.85, rotation: 40, duration: Math.max(0.25, tEnd - t0 - 0.32) }, t0 + 0.32);
        tl.set(el, { visibility: "hidden" }, tEnd);
        return;
      }

      // Default: sweat_beads
      el.innerHTML = _svgSweat();
      containerEl.appendChild(el);
      tl.set(el, { visibility: "visible", opacity: 1 }, t0);
      tl.fromTo(
        el,
        { y: -14, scale: 0.35, rotation: -8 },
        { y: 38, scale: 1.05, rotation: 6, duration: Math.max(0.35, tEnd - t0), ease: "back.out(1.6)" },
        t0
      );
      tl.set(el, { visibility: "hidden" }, tEnd);
    });
  }

  return { applyParallaxMotion, mountMicroVfx };
});
