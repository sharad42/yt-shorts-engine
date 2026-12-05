/**
 * Balsa 3D Engine v3 — True Directional Motion-Blur Whip-Pans & Crash Zooms.
 * Enforces:
 *   - 150ms (0.150s) directional motion-blur whip transitions
 *   - 4% physical spring overshoot landing protected by 1.12 bleed scale
 *   - HARD BAN on opacity crossfades and raw split-screen wipes
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.V3WhipTransitions = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  const ALLOWED_TRANSITIONS = new Set([
    "whip_left_blur",
    "whip_right_blur",
    "whip_up_blur",
    "whip_down_blur",
    "crash_zoom_blur",
  ]);

  const DEFAULTS = {
    duration: 0.15,      // 150ms exact whip duration
    preOverlap: 0.075,   // half before cut, half landing into new shot
    overshootFrac: 0.04, // 4% physical spring overshoot
    bleedScale: 1.12,    // > 2 * overshootFrac prevents black void exposure
  };

  function resolveVector(kind) {
    switch (kind) {
      case "whip_left_blur":
        return { axis: "x", dir: -1, span: 1080, filter: "url(#v3-blur-x)", skewProp: "skewX", skewDeg: 9 };
      case "whip_right_blur":
        return { axis: "x", dir: 1, span: 1080, filter: "url(#v3-blur-x)", skewProp: "skewX", skewDeg: -9 };
      case "whip_up_blur":
        return { axis: "y", dir: -1, span: 1920, filter: "url(#v3-blur-y)", skewProp: "skewY", skewDeg: 7 };
      case "whip_down_blur":
        return { axis: "y", dir: 1, span: 1920, filter: "url(#v3-blur-y)", skewProp: "skewY", skewDeg: -7 };
      default:
        return null;
    }
  }

  /**
   * Bind a 150ms directional motion-blur whip-pan or crash-zoom-blur between outSel and inSel.
   * Zero opacity crossfades and zero split-screen wipes.
   */
  function addWhipTransition(tl, outSel, inSel, cutSec, kind, opts) {
    if (!ALLOWED_TRANSITIONS.has(kind)) {
      throw new Error(
        `Disallowed transition kind "${kind}". Engine v3 forbids wipes/crossfades; use one of: ${Array.from(ALLOWED_TRANSITIONS).join(", ")}`
      );
    }

    const cfg = Object.assign({}, DEFAULTS, opts || {});
    const t0 = Math.max(0, cutSec - cfg.preOverlap);
    const tEnd = t0 + cfg.duration;
    const vec = resolveVector(kind);

    if (vec) {
      const { axis, dir, span, filter, skewProp, skewDeg } = vec;
      const overshootPx = Math.round(span * cfg.overshootFrac);
      const tMain = cfg.duration * 0.62;
      const tSettle = cfg.duration * 0.38;

      // Hard visibility snap only (zero opacity interpolation)
      tl.set(inSel, { visibility: "visible", zIndex: 4, filter: filter }, t0);
      tl.set(outSel, { zIndex: 2, filter: filter }, t0);

      // Outgoing shot whips rapidly away in opposite direction with directional blur
      const outFrom = { scale: 1.0 };
      outFrom[axis] = 0;
      outFrom[skewProp] = 0;
      const outTo = { scale: 1.06, duration: cfg.duration * 0.72, ease: "power2.in" };
      outTo[axis] = -dir * Math.round(span * 0.55);
      outTo[skewProp] = skewDeg;
      tl.fromTo(outSel, outFrom, outTo, t0);

      // Incoming shot whips across full viewport past 0 by 4% overshoot, then springs cleanly to 0
      const inFrom = { scale: cfg.bleedScale };
      inFrom[axis] = dir * span;
      inFrom[skewProp] = skewDeg;
      const inMid = { scale: cfg.bleedScale, duration: tMain, ease: "power3.out" };
      inMid[axis] = -dir * overshootPx;
      inMid[skewProp] = -skewDeg * 0.35;
      tl.fromTo(inSel, inFrom, inMid, t0);

      // Clear directional blur as spring settles back from 4% overshoot
      tl.set(inSel, { filter: "none" }, t0 + tMain);
      const inSettle = { scale: 1.0, duration: tSettle, ease: "back.out(1.6)" };
      inSettle[axis] = 0;
      inSettle[skewProp] = 0;
      tl.to(inSel, inSettle, t0 + tMain);

      tl.set(outSel, { visibility: "hidden", filter: "none", clearProps: "zIndex" }, tEnd + 0.01);
      tl.set(inSel, { filter: "none", clearProps: "zIndex" }, tEnd + 0.01);
      return { kind, duration: cfg.duration, overshootPx };
    }

    // crash_zoom_blur: zero opacity crossfade! Outgoing zooms in with blur, hard-cuts at midpoint, incoming snaps in & rebounds 4%
    const half = cfg.duration * 0.5;
    tl.set(outSel, { zIndex: 3, filter: "url(#v3-blur-zoom)" }, t0);
    tl.fromTo(
      outSel,
      { scale: 1.0, rotation: 0 },
      { scale: 1.68, rotation: -1.8, duration: half, ease: "power3.in" },
      t0
    );

    // Exact cut handoff at cutSec (no opacity fade!)
    tl.set(outSel, { visibility: "hidden", filter: "none", clearProps: "zIndex" }, cutSec);
    tl.set(inSel, { visibility: "visible", zIndex: 4, filter: "url(#v3-blur-zoom)" }, cutSec);
    tl.fromTo(
      inSel,
      { scale: 1.44, rotation: 1.5 },
      { scale: 1.0 - cfg.overshootFrac, rotation: 0, duration: half * 0.65, ease: "power3.out" },
      cutSec
    );
    tl.set(inSel, { filter: "none" }, cutSec + half * 0.65);
    tl.to(
      inSel,
      { scale: 1.0, duration: half * 0.55, ease: "back.out(1.8)" },
      cutSec + half * 0.65
    );
    tl.set(inSel, { filter: "none", clearProps: "zIndex" }, tEnd + 0.02);

    return { kind: "crash_zoom_blur", duration: cfg.duration, overshootPx: 0 };
  }

  return { addWhipTransition, ALLOWED_TRANSITIONS, DEFAULTS };
});
