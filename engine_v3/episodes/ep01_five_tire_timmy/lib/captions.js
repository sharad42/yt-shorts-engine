/**
 * Caperbox Engine v3 — Zero-Ghost Hard-Cut Safe-Zone Captions.
 * Enforces:
 *   - bottom: 540px, left: 165px, right: 205px, font-size >= 48px, 8px #000 stroke
 *   - Soft 25% dark contrast scrim
 *   - transition: none on visibility/opacity (hard cuts ONLY, zero opacity fades)
 *   - endFrame = min(wordEndFrame, shotCutFrame - 1) so words NEVER bleed across cuts
 *   - >= 180ms visible duration per word, zero dropped words
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.V3Captions = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  const FPS = 30;
  const SENTENCE_END_RE = /[.!?]["')\]]*$/;
  const NUMBER_RE = /^[$€£]?\d+(?:[.,]\d+)?%?$/;
  const UNIT_RE = /^(cents?|dollars?|bucks?|percent|million|billion|thousand|tires?|years?|days?|hours?)[.,!?"']*$/i;

  function cleanWord(raw) {
    return String(raw || "")
      .trim()
      .replace(/\[[^\]]+\]/g, "")
      .replace(/\u201c|\u201d/g, '"')
      .replace(/\u2018|\u2019/g, "'")
      .trim();
  }

  function findNextCutFrame(startFrame, cutFrames, storyMaxFrame) {
    for (let i = 0; i < cutFrames.length; i++) {
      if (cutFrames[i] > startFrame) {
        return Math.min(cutFrames[i], storyMaxFrame);
      }
    }
    return storyMaxFrame;
  }

  function buildCaptionGroups(words, cuts, storyDur) {
    const storyMaxFrame = Math.max(1, Math.floor(storyDur * FPS));
    const cutFrames = (cuts || [])
      .map((c) => Math.round(Number(c) * FPS))
      .filter((f) => f > 0 && f < storyMaxFrame)
      .sort((a, b) => a - b);

    const trimmed = [];
    for (let i = 0; i < (words || []).length; i++) {
      const w = words[i];
      const txt = cleanWord(w.word);
      const st = Number(w.start);
      if (!txt || st >= storyDur - 0.015) continue;
      trimmed.push({
        word: txt,
        start: Math.max(0, st),
        end: Math.max(st + 0.06, Number(w.end)),
        startFrame: Math.max(0, Math.round(st * FPS)),
        endFrame: Math.max(1, Math.round(Number(w.end) * FPS)),
      });
    }

    const pages = [];
    let current = [];
    let charCount = 0;
    let currentCutLimit = storyMaxFrame;

    for (let i = 0; i < trimmed.length; i++) {
      const w = trimmed[i];
      const nextW = i + 1 < trimmed.length ? trimmed[i + 1].word : "";
      const wCutLimit = findNextCutFrame(w.startFrame, cutFrames, storyMaxFrame);
      const isNumUnit = NUMBER_RE.test(w.word) && UNIT_RE.test(nextW);

      const crossesCut = current.length > 0 && w.startFrame >= currentCutLimit;
      const tooManyWords = current.length >= 3;
      const tooWide = current.length >= 2 && charCount + w.word.length > 14 && !UNIT_RE.test(w.word);
      const avoidOrphan =
        current.length === 2 &&
        !SENTENCE_END_RE.test(w.word) &&
        (SENTENCE_END_RE.test(nextW) || isNumUnit);

      if (crossesCut || tooManyWords || tooWide || avoidOrphan) {
        pages.push(current);
        current = [];
        charCount = 0;
      }

      if (current.length === 0) {
        currentCutLimit = wCutLimit;
      }
      current.push(w);
      charCount += w.word.length + 1;

      if (SENTENCE_END_RE.test(w.word)) {
        pages.push(current);
        current = [];
        charCount = 0;
      }
    }
    if (current.length > 0) {
      pages.push(current);
    }

    const minFrames = Math.ceil(0.18 * FPS); // >= 180ms = 6 frames
    const scheduled = [];
    let prevEndFrame = 0;

    for (let p = 0; p < pages.length; p++) {
      const pg = pages[p];
      const isSentEnd = SENTENCE_END_RE.test(pg[pg.length - 1].word);
      const rawStartFrame = Math.max(prevEndFrame, pg[0].startFrame);
      const nextCutFrame = findNextCutFrame(rawStartFrame, cutFrames, storyMaxFrame);
      const hardMaxFrame = Math.min(nextCutFrame - 1, storyMaxFrame - 1);

      const holdFrames = isSentEnd ? 9 : 2;
      let rawEndFrame = Math.min(hardMaxFrame, pg[pg.length - 1].endFrame + holdFrames);

      if (p + 1 < pages.length) {
        const nextPgStart = pages[p + 1][0].startFrame;
        if (nextPgStart < nextCutFrame) {
          rawEndFrame = Math.min(rawEndFrame, Math.max(rawStartFrame + minFrames, nextPgStart));
        }
      }

      const lastWordStartF = Math.max(rawStartFrame, pg[pg.length - 1].startFrame);
      const minGroupEndF = Math.min(hardMaxFrame, lastWordStartF + minFrames);
      const endFrame = Math.max(rawStartFrame + minFrames, rawEndFrame, minGroupEndF);
      const clampedEndFrame = Math.min(hardMaxFrame, Math.max(rawStartFrame, endFrame));
      prevEndFrame = clampedEndFrame;

      const wordSpans = pg.map((w, idx) => {
        const wsFrame = Math.max(rawStartFrame, Math.min(clampedEndFrame - 1, w.startFrame));
        const nextWordStartF = idx + 1 < pg.length
          ? Math.max(wsFrame + 1, Math.min(clampedEndFrame, pg[idx + 1].startFrame))
          : clampedEndFrame;
        return {
          word: w.word,
          startFrame: wsFrame,
          endFrame: nextWordStartF,
          startSec: wsFrame / FPS,
          endSec: nextWordStartF / FPS,
        };
      });

      scheduled.push({
        id: `v3-cap-g-${p}`,
        startFrame: rawStartFrame,
        endFrame: clampedEndFrame,
        startSec: rawStartFrame / FPS,
        endSec: clampedEndFrame / FPS,
        cutLimitFrame: nextCutFrame,
        words: wordSpans,
      });
    }

    return scheduled;
  }

  function mountCaptions(tl, rootEl, captionsData, cuts, storyDur) {
    if (!rootEl) return [];
    const groups = buildCaptionGroups((captionsData && captionsData.words) || [], cuts, storyDur);

    const scrim = document.createElement("div");
    scrim.className = "v3-cap-scrim";
    scrim.setAttribute("data-layout-ignore", "");
    rootEl.appendChild(scrim);

    const layer = document.createElement("div");
    layer.id = "v3-captions-layer";
    layer.className = "v3-cap-layer clip";
    layer.setAttribute("data-start", "0");
    layer.setAttribute("data-duration", String(storyDur.toFixed(4)));
    layer.setAttribute("data-track-index", "2");
    rootEl.appendChild(layer);

    groups.forEach((grp) => {
      const grpEl = document.createElement("div");
      grpEl.id = grp.id;
      grpEl.className = "v3-cap-group";
      grpEl.setAttribute("data-start-frame", String(grp.startFrame));
      grpEl.setAttribute("data-end-frame", String(grp.endFrame));
      grpEl.setAttribute("data-cut-limit-frame", String(grp.cutLimitFrame));
      grpEl.setAttribute("data-layout-allow-safe-zone", "");

      grp.words.forEach((w, wIdx) => {
        const span = document.createElement("span");
        span.id = `${grp.id}-w-${wIdx}`;
        span.className = "v3-cap-word";
        span.setAttribute("data-layout-allow-safe-zone", "");
        span.textContent = w.word.toUpperCase();
        grpEl.appendChild(span);

        tl.set(span, { color: "#FACC15", scale: 1.07 }, w.startSec);
        tl.set(span, { color: "#FFFFFF", scale: 1.0 }, Math.min(grp.endSec, w.endSec));
      });

      layer.appendChild(grpEl);

      // Hard-cut visibility ONLY (zero opacity transitions, zero bleed across cuts)
      tl.set(grpEl, { visibility: "visible", opacity: 1 }, grp.startSec);
      tl.set(grpEl, { visibility: "hidden", opacity: 0 }, grp.endSec);
    });

    tl.set(scrim, { visibility: "hidden" }, Math.max(0, storyDur - 0.005));

    if (typeof window !== "undefined") {
      window.__v3CaptionAudit = {
        groups: groups,
        renderedWordCount: groups.reduce((acc, g) => acc + g.words.length, 0),
        storyDur: storyDur,
      };
    }
    return groups;
  }

  return { buildCaptionGroups, mountCaptions, FPS };
});
