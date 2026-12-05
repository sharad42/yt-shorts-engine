/**
 * Balsa 3D Path B — Weighted Whip-Pan & Zoom Camera Bridge Library (HyperFrames GSAP).
 * Delivers 0.16-0.20s directional camera bridges with directional motion blur (#video-stage)
 * and a true 3-5% physical spring overshoot bounce protected by scale >= 1.10 bleed (0 seams).
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.BalsaTransitions = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  const DEFAULTS = {
    duration: 0.18,
    preOverlap: 0.08,
    overshootFrac: 0.04, // 4% physical overshoot inside [3%, 5%]
    bleedScale: 1.10,    // > overshootFrac * 2 so frame edge never exposes canvas void
  };

  function resolveDirectionVector(kind) {
    switch (kind) {
      case "whip-left":
        return { axis: "x", dir: -1, span: 1080 };
      case "whip-right":
        return { axis: "x", dir: 1, span: 1080 };
      case "whip-up":
        return { axis: "y", dir: -1, span: 1920 };
      case "whip-down":
        return { axis: "y", dir: 1, span: 1920 };
      default:
        return null;
    }
  }

  /**
   * Bind a weighted whip-pan, crash-zoom-in, or whip-pull-back bridge between outSel and inSel.
   * Requires #video-stage data-motion-blur="on" data-motion-blur-shutter="240" for trail streaks.
   */
  function addCameraBridge(tl, outSel, inSel, cutSec, kind, opts) {
    const cfg = Object.assign({}, DEFAULTS, opts || {});
    const t0 = Math.max(0, cutSec - cfg.preOverlap);
    const vec = resolveDirectionVector(kind);

    if (vec) {
      const { axis, dir, span } = vec;
      const overshootPx = Math.round(span * cfg.overshootFrac);
      const tMain = cfg.duration * 0.68;
      const tSettle = cfg.duration * 0.32;

      tl.set(inSel, { zIndex: 4 }, t0);
      tl.set(outSel, { zIndex: 2 }, t0);

      // Outgoing clip accelerates out underneath incoming clip (never exposes background)
      const outTo = { scale: 1.06, duration: cfg.duration * 0.85, ease: "power2.in" };
      outTo[axis] = -dir * Math.round(span * 0.42);
      const outFrom = { scale: 1.0 };
      outFrom[axis] = 0;
      tl.fromTo(outSel, outFrom, outTo, t0);

      // Incoming clip whips across viewport and slams ~4% past 0 before settling back crisply
      const inFrom = { scale: cfg.bleedScale };
      inFrom[axis] = dir * span;
      const inMid = { scale: cfg.bleedScale, duration: tMain, ease: "power3.out" };
      inMid[axis] = -dir * overshootPx;
      tl.fromTo(inSel, inFrom, inMid, t0);

      const inEnd = { scale: 1.0, duration: tSettle, ease: "power2.inOut" };
      inEnd[axis] = 0;
      tl.to(inSel, inEnd, t0 + tMain);

      tl.set([inSel, outSel], { clearProps: "zIndex" }, t0 + cfg.duration + 0.02);
      return { kind, overshootPx, duration: cfg.duration };
    }

    if (kind === "whip-pull-back") {
      tl.set(inSel, { zIndex: 4 }, t0);
      tl.set(outSel, { zIndex: 2 }, t0);
      tl.fromTo(outSel, { scale: 1.0, opacity: 1 }, { scale: 0.84, opacity: 0.25, duration: cfg.duration * 0.72, ease: "power3.in" }, t0);
      tl.fromTo(inSel, { scale: 1.56, opacity: 0.0 }, { scale: 1.0, opacity: 1.0, duration: cfg.duration, ease: "back.out(1.25)" }, t0);
      tl.set([inSel, outSel], { clearProps: "zIndex" }, t0 + cfg.duration + 0.02);
      return { kind, overshootPx: 0, duration: cfg.duration };
    }

    // Default: crash-zoom-in with slight spring settle
    tl.set(inSel, { zIndex: 4 }, t0);
    tl.set(outSel, { zIndex: 2 }, t0);
    tl.fromTo(outSel, { scale: 1.0, rotation: 0 }, { scale: 1.48, rotation: -1.6, duration: cfg.duration * 0.72, ease: "power3.in" }, t0);
    tl.fromTo(inSel, { scale: 1.42, rotation: 1.6, opacity: 0.0 }, { scale: 1.0, rotation: 0, opacity: 1.0, duration: cfg.duration, ease: "back.out(1.22)" }, t0);
    tl.set([inSel, outSel], { clearProps: "zIndex" }, t0 + cfg.duration + 0.02);
    return { kind: "crash-zoom-in", overshootPx: 0, duration: cfg.duration };
  }

  return { addCameraBridge, DEFAULTS };
});
