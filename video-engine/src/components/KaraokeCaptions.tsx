import React, { useMemo } from "react";
import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { CaptionsData, SceneShot, WordTimestamp } from "../types/scene";

interface KaraokeCaptionsProps {
  captions: CaptionsData;
  activeShot?: SceneShot;
}

const SENTENCE_END_RE = /[.!?]["')\]]*$/;

/**
 * Group words into crisp 1-3 word pages based on character budget while
 * strictly flushing at sentence-ending punctuation (`.`, `!`, `?`) so chunks
 * never bridge across two sentences or adjacent visual cuts.
 */
export function buildCaptionPages(words: WordTimestamp[]): WordTimestamp[][] {
  const pages: WordTimestamp[][] = [];
  let current: WordTimestamp[] = [];
  let charCount = 0;

  for (const w of words) {
    const trimmed = w.word.trim();
    const cleanLen = trimmed.length;
    if (
      current.length >= 3 ||
      (current.length >= 2 && charCount + cleanLen > 14)
    ) {
      pages.push(current);
      current = [];
      charCount = 0;
    }
    current.push(w);
    charCount += cleanLen + 1;

    if (SENTENCE_END_RE.test(trimmed)) {
      pages.push(current);
      current = [];
      charCount = 0;
    }
  }
  if (current.length > 0) {
    pages.push(current);
  }
  return pages;
}

export const KaraokeCaptions: React.FC<KaraokeCaptionsProps> = ({
  captions,
  activeShot,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const { pages, wordToPageIndex } = useMemo(() => {
    const built = buildCaptionPages(captions.words);
    const lookup: number[] = [];
    built.forEach((pg, pgIdx) => {
      pg.forEach(() => lookup.push(pgIdx));
    });
    return { pages: built, wordToPageIndex: lookup };
  }, [captions.words]);

  if (captions.words.length === 0 || frame >= captions.durationInFrames) {
    return null;
  }

  let activeWordIndex = -1;
  for (let i = 0; i < captions.words.length; i++) {
    if (captions.words[i].startFrame <= frame) {
      activeWordIndex = i;
    } else {
      break;
    }
  }

  if (activeWordIndex === -1) {
    return null;
  }

  const pageIndex = wordToPageIndex[activeWordIndex] ?? 0;
  const currentPage = pages[pageIndex];
  if (!currentPage || currentPage.length === 0) {
    return null;
  }

  const pageFirstStart = currentPage[0].startFrame;
  const pageEndFrame = currentPage[currentPage.length - 1].endFrame;

  // Never bleed a closed sentence's final word across into the next visual shot
  if (activeShot && pageEndFrame <= activeShot.startFrame && pageFirstStart < activeShot.startFrame) {
    return null;
  }
  if (frame > pageEndFrame + 12 && pageIndex === pages.length - 1) {
    return null;
  }

  return (
    <div
      style={{
        position: "absolute",
        bottom: 600,
        left: 140,
        right: 140,
        display: "flex",
        justifyContent: "center",
        pointerEvents: "none",
        zIndex: 40,
      }}
    >
      <div
        style={{
          maxWidth: 800,
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          alignItems: "center",
          gap: "12px 30px",
        }}
      >
        {currentPage.map((item, idx) => {
          const isActive = frame >= item.startFrame && frame <= item.endFrame;
          const isSpoken = frame >= item.startFrame;

          const popProgress = isActive
            ? spring({
                frame: frame - item.startFrame,
                fps,
                config: { damping: 12, stiffness: 280, mass: 0.48 },
              })
            : 0;

          const scale = isActive ? 1.0 + 0.12 * popProgress : 1.0;

          return (
            <span
              key={`${pageIndex}-${idx}-${item.word}`}
              style={{
                display: "inline-block",
                padding: "0 6px",
                fontFamily: "'Montserrat', 'Inter', 'Arial Black', system-ui, sans-serif",
                fontWeight: 900,
                fontSize: 56,
                lineHeight: 1.15,
                letterSpacing: "0.02em",
                textTransform: "uppercase",
                color: isActive
                  ? "#FACC15"
                  : isSpoken
                    ? "#FFFFFF"
                    : "#E2E8F0",
                transform: `scale(${scale.toFixed(4)})`,
                paintOrder: "stroke fill",
                WebkitTextStroke: "10px #000000",
                textShadow:
                  "0 5px 0 #000000, 0 10px 22px rgba(0, 0, 0, 0.9)",
              }}
            >
              {item.word}
            </span>
          );
        })}
      </div>
    </div>
  );
};
