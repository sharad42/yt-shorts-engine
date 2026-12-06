#!/usr/bin/env python3
"""M2.3 regression tests: apostrophe-aware English normalization, length-aware ASR scoring, and human-review warnings."""

from __future__ import annotations

import csv
import json
import unittest
from pathlib import Path

from engine_v3.build_audio import (
    evaluate_asr_lines,
    normalize_en,
)
from engine_v3.config import (
    ASR_CANDIDATE_FLOOR_LONG,
    ASR_CANDIDATE_FLOOR_MEDIUM,
    ASR_CANDIDATE_FLOOR_SHORT,
    EPISODES_DIR,
    MIN_ASR_MATCH_RATIO,
)
from engine_v3.validate_v3 import _enrich_asr_rows_from_manifest


class TestApostropheAwareNormalization(unittest.TestCase):
    """Verify contraction expansion preserves legitimate words across case, punctuation, and possessives."""

    def test_contraction_vs_legitimate_word_pairs(self) -> None:
        self.assertEqual(normalize_en("its"), ["its"])
        self.assertEqual(normalize_en("it's"), ["it", "is"])
        self.assertEqual(normalize_en("were"), ["were"])
        self.assertEqual(normalize_en("we're"), ["we", "are"])
        self.assertEqual(normalize_en("ill"), ["ill"])
        self.assertEqual(normalize_en("I'll"), ["i", "will"])
        self.assertEqual(normalize_en("hell"), ["hell"])
        self.assertEqual(normalize_en("he'll"), ["he", "will"])
        self.assertEqual(normalize_en("shell"), ["shell"])
        self.assertEqual(normalize_en("she'll"), ["she", "will"])

    def test_case_insensitivity_and_surrounding_punctuation(self) -> None:
        self.assertEqual(normalize_en("ITS steel shutters"), ["its", "steel", "shutters"])
        self.assertEqual(normalize_en('"IT\'S!" (We\'re) I\'LL, he\'ll... she\'ll?'), [
            "it", "is", "we", "are", "i", "will", "he", "will", "she", "will",
        ])
        self.assertEqual(normalize_en("WERE ILL HELL"), ["were", "ill", "hell"])
        self.assertEqual(normalize_en("'It\u2019s' \u2014 we\u2019re"), ["it", "is", "we", "are"])

    def test_possessives_and_cant_expansion(self) -> None:
        self.assertEqual(normalize_en("Tim's receipt at Rex's counter"), ["tims", "receipt", "at", "rexs", "counter"])
        self.assertEqual(normalize_en("Shutters"), normalize_en("Shutter's"))
        self.assertEqual(normalize_en("boss' office"), ["boss", "office"])
        self.assertEqual(normalize_en("can't"), ["cannot"])
        self.assertEqual(normalize_en("cant"), ["cannot"])
        self.assertEqual(normalize_en("won't"), ["will", "not"])

    def test_number_currency_and_clock_normalization(self) -> None:
        self.assertEqual(normalize_en("$200"), ["two", "hundred", "dollars"])
        self.assertEqual(normalize_en("8:10"), ["eight", "ten"])
        self.assertEqual(normalize_en("8-10"), ["eight", "ten"])
        self.assertEqual(normalize_en("1,500"), ["one", "thousand", "five", "hundred"])
        self.assertEqual(normalize_en("fifteen hundred"), ["fifteen", "hundred"])


class TestLengthAwareCandidateScoring(unittest.TestCase):
    """Verify candidate per-line thresholds, aggregate gate interaction, and boundary vocalization rules."""

    @staticmethod
    def _long_passing_rows(count: int = 20) -> list[tuple[dict, str]]:
        text = "Ten crisp words matched perfectly across every single trial line."
        return [
            ({"line": idx + 1, "shot_id": f"shot_{idx+1:02d}", "character_id": "narrator", "text": text}, text)
            for idx in range(count)
        ]

    def test_short_line_defect_fails_despite_high_aggregate(self) -> None:
        records = self._long_passing_rows(20) + [
            ({"line": 21, "shot_id": "shot_21", "character_id": "big_rex", "text": "Rex roared."}, "Completely wrong"),
        ]
        res = evaluate_asr_lines(records)
        self.assertTrue(res["aggregate_passed"])
        self.assertGreaterEqual(res["match_ratio"], MIN_ASR_MATCH_RATIO)
        self.assertFalse(res["passed"])
        self.assertEqual(res["failing_line_ids"], ["L21"])
        short_line = res["lines"][-1]
        self.assertEqual(short_line["candidate_floor"], ASR_CANDIDATE_FLOOR_SHORT)
        self.assertEqual(short_line["adjusted_ratio"], 0.0)
        self.assertFalse(short_line["passed_line"])
        self.assertTrue(short_line["human_review_required"])

    def test_short_line_partial_match_passes_with_warning(self) -> None:
        records = [
            ({"line": 1, "shot_id": "shot_01", "character_id": "tim", "text": "Tough day, Rex?"}, "Tough night, Rex."),
        ]
        res = evaluate_asr_lines(records, min_aggregate_ratio=0.50)
        line = res["lines"][0]
        self.assertEqual(line["candidate_floor"], ASR_CANDIDATE_FLOOR_SHORT)
        self.assertAlmostEqual(line["adjusted_ratio"], 2 / 3, places=3)
        self.assertTrue(line["passed_line"])
        self.assertIn("possible_genuine_mismatch", line["categories"])
        self.assertTrue(line["human_review_required"])

    def test_medium_and_long_line_defects_caught(self) -> None:
        med_records = self._long_passing_rows(20) + [
            (
                {"line": 21, "shot_id": "shot_21", "character_id": "narrator", "text": "One two three four five"},
                "One eight nine ten eleven",
            ),
        ]
        med_res = evaluate_asr_lines(med_records)
        self.assertTrue(med_res["aggregate_passed"])
        self.assertFalse(med_res["passed"])
        self.assertEqual(med_res["failing_line_ids"], ["L21"])
        self.assertEqual(med_res["lines"][-1]["candidate_floor"], ASR_CANDIDATE_FLOOR_MEDIUM)

        long_records = self._long_passing_rows(20) + [
            (
                {"line": 21, "shot_id": "shot_21", "character_id": "narrator",
                 "text": "alpha bravo charlie delta echo foxtrot golf hotel india juliet"},
                "alpha bravo charlie wrong1 wrong2 wrong3 wrong4 wrong5 wrong6 juliet",
            ),
        ]
        long_res = evaluate_asr_lines(long_records)
        self.assertTrue(long_res["aggregate_passed"])
        self.assertFalse(long_res["passed"])
        self.assertEqual(long_res["failing_line_ids"], ["L21"])
        self.assertEqual(long_res["lines"][-1]["candidate_floor"], ASR_CANDIDATE_FLOOR_LONG)

    def test_aggregate_below_min_still_fails_when_all_lines_clear_floors(self) -> None:
        # 10 words expected vs 8 matching + 2 mismatched -> per-line ratio ~0.80 >= 0.80, but aggregate < 0.90
        records = [
            (
                {"line": idx + 1, "shot_id": f"shot_{idx+1:02d}", "character_id": "narrator",
                 "text": "one two three four five six seven eight nine ten"},
                "one two three four five six seven eight wrong1 wrong2",
            )
            for idx in range(5)
        ]
        res = evaluate_asr_lines(records)
        self.assertTrue(all(line["passed_line"] for line in res["lines"]))
        self.assertFalse(res["aggregate_passed"])
        self.assertFalse(res["passed"])
        self.assertLess(res["match_ratio"], MIN_ASR_MATCH_RATIO)

    def test_boundary_nonlexical_requires_emotion_tag_and_never_strips_interior(self) -> None:
        tagged = (
            {"line": 5, "character_id": "big_rex", "emotion_tag": "[laughing loudly]",
             "text": "Five-Tire Timmy just went broke!"},
            "Ha ha ha! Five-Tire Timmy just went broke!",
        )
        res_tagged = evaluate_asr_lines([tagged], min_aggregate_ratio=0.80)
        line_tagged = res_tagged["lines"][0]
        self.assertAlmostEqual(line_tagged["raw_ratio"], 0.80, places=3)
        self.assertEqual(line_tagged["adjusted_ratio"], 1.0)
        self.assertEqual(line_tagged["stripped_boundary_tokens"], ["ha", "ha", "ha"])
        self.assertIn("non_lexical_vocalization", line_tagged["categories"])
        self.assertTrue(line_tagged["human_review_required"])

        untagged = (
            {"line": 5, "character_id": "big_rex", "emotion_tag": "",
             "text": "Five-Tire Timmy just went broke!"},
            "Ha ha ha! Five-Tire Timmy just went broke!",
        )
        res_untagged = evaluate_asr_lines([untagged], min_aggregate_ratio=0.70)
        line_untagged = res_untagged["lines"][0]
        self.assertEqual(line_untagged["stripped_boundary_tokens"], [])
        self.assertEqual(line_untagged["raw_ratio"], line_untagged["adjusted_ratio"])
        self.assertIn("possible_genuine_mismatch", line_untagged["categories"])

        interior = (
            {"line": 5, "character_id": "big_rex", "emotion_tag": "[laughing loudly]",
             "text": "Five-Tire Timmy just went broke!"},
            "Five-Tire Timmy ha ha just went broke!",
        )
        res_interior = evaluate_asr_lines([interior], min_aggregate_ratio=0.70)
        line_interior = res_interior["lines"][0]
        self.assertEqual(line_interior["stripped_boundary_tokens"], [])
        self.assertEqual(line_interior["raw_ratio"], line_interior["adjusted_ratio"])
        self.assertIn("possible_genuine_mismatch", line_interior["categories"])


class TestMismatchClassificationsAndWarnings(unittest.TestCase):
    """Verify homophones, genuine mismatches, harmless numeric equivalence, and numeric-vs-proof warnings."""

    def test_homophone_and_homograph_always_warn(self) -> None:
        res = evaluate_asr_lines([
            ({"line": 10, "character_id": "narrator",
              "text": "Hour one, forty drivers flashed photos of Tim's receipt at Rex's counter."},
             "Our one 40 drivers flashed photos of Tim's receipt at Rex's counter."),
            ({"line": 12, "character_id": "narrator",
              "text": "Hour three, Rex took a crowbar to his price match billboard."},
             "Our three, Rex took a crowbar to his price match billboard."),
            ({"line": 2, "character_id": "narrator",
              "text": "Please record the final tire sale right before sunset."},
             "Please record the final tire sale write before sunset."),
        ])
        for line in res["lines"]:
            self.assertTrue(line["passed_line"])
            self.assertIn("asr_uncertainty_homophone", line["categories"])
            self.assertTrue(line["human_review_required"])

    def test_harmless_number_equivalence_vs_actual_number_mismatch(self) -> None:
        ok_num = evaluate_asr_lines([
            ({"line": 19, "character_id": "narrator",
              "text": "Tim capped his hit at five tires, while Rex bled on fifteen hundred."},
             "Tim capped his hit at five tires while Rex bled on 1,500."),
        ], min_aggregate_ratio=0.80)["lines"][0]
        self.assertEqual(ok_num["categories"], ["harmless_normalization"])
        self.assertFalse(ok_num["human_review_required"])

        bad_num = evaluate_asr_lines([
            ({"line": 19, "character_id": "narrator",
              "text": "Tim capped his hit at five tires, while Rex bled on fifteen hundred."},
             "Tim capped his hit at five tires while Rex bled on 1,400."),
        ], min_aggregate_ratio=0.70)["lines"][0]
        self.assertIn("possible_genuine_mismatch", bad_num["categories"])
        self.assertTrue(bad_num["human_review_required"])

    def test_genuine_mismatch_its_vs_at_and_tire_vs_tired(self) -> None:
        res = evaluate_asr_lines([
            ({"line": 15, "character_id": "narrator",
              "text": "Rex's flagship warehouse slammed its steel shutters dead."},
             "Rex's flagship warehouse slammed at Steel Shutter's dead."),
        ], min_aggregate_ratio=0.80)
        line15 = res["lines"][0]
        self.assertEqual(line15["expected_word_count"], 8)
        self.assertEqual(line15["expected_tokens"][4], "its")
        self.assertEqual(line15["raw_ratio"], 0.875)
        self.assertIn("possible_genuine_mismatch", line15["categories"])
        self.assertTrue(line15["human_review_required"])


class TestEpisode1BaselineRegression(unittest.TestCase):
    """Run all 23 Episode 1 lines offline using frozen Whisper transcripts + M2 manifest/voice metadata."""

    def test_ep01_23_lines_regression(self) -> None:
        ep_dir = EPISODES_DIR / "ep01_five_tire_timmy"
        manifest = json.loads((ep_dir / "episode_manifest.json").read_text(encoding="utf-8"))
        voice_meta = json.loads((ep_dir / "audio" / "voice_lines_meta.json").read_text(encoding="utf-8"))
        rows = _enrich_asr_rows_from_manifest(voice_meta["lines"], manifest)

        # Frozen recognized transcripts from M1.2 live Whisper base.en run
        heard_by_line_id = {
            "L01": "Tim sold $200 tires for 9 bucks.",
            "L02": "He stocked just five, burning $955.",
            "L03": "Then he locked up and taped one yellow receipt outside.",
            "L04": "Across the road, Megatire Boss Rex spat coffee, laughing.",
            "L05_a": "Ha ha ha! Five tired Timmy just went broke!",
            "L05_b": "Rex roared.",
            "L06": "Send his leftovers straight to me.",
            "L07": "By 8-10, a mob jammed Tim's locked gate.",
            "L08": "Angry drivers flooded straight into Rex's giant warehouse.",
            "L09": "Rex grinned behind his register while Tim sipped coffee.",
            "L10": "Our one 40 drivers flashed photos of Tim's receipt at Rex's counter.",
            "L11": "Our two honking cars jammed three blocks for $9 tires.",
            "L12": "Our three, Rex took a crowbar to his price match billboard.",
            "L13_a": "Stop selling tires!",
            "L13_b": "Rex shrieked as 50 phones zoomed in.",
            "L14": "By sunset, his register bled nearly $300,000.",
            "L15": "Rex's flagship warehouse slammed at Steel Shutter's dead.",
            "L16_a": "Tough day, Rex.",
            "L16_b": "Tim smirked from across the street.",
            "L17": "Never wrestle a giant. Just drop a marble under his boots.",
            "L18": "In business, that is Judo Economics.",
            "L19": "Tim capped his hit at five tires while Rex bled on 1,500.",
            "L20": "Turns out five tire Timmy only ever needed five.",
        }
        line_ids = [
            "L01", "L02", "L03", "L04", "L05_a", "L05_b", "L06", "L07", "L08", "L09",
            "L10", "L11", "L12", "L13_a", "L13_b", "L14", "L15", "L16_a", "L16_b",
            "L17", "L18", "L19", "L20",
        ]
        records = [(rows[i], heard_by_line_id[lid]) for i, lid in enumerate(line_ids)]
        res = evaluate_asr_lines(records, min_aggregate_ratio=MIN_ASR_MATCH_RATIO)

        self.assertTrue(res["passed"])
        self.assertEqual(res["expected_words"], 189)
        self.assertAlmostEqual(res["raw_match_ratio"], 0.9372, places=4)
        self.assertAlmostEqual(res["match_ratio"], 0.9446, places=4)
        self.assertEqual(res["failing_line_ids"], [])
        self.assertEqual(res["flagged_line_ids"], ["L04", "L05_a", "L10", "L11", "L12", "L15"])

        by_id = {entry["line_id"]: entry for entry in res["lines"]}
        self.assertAlmostEqual(by_id["L05_a"]["raw_ratio"], 0.6667, places=3)
        self.assertAlmostEqual(by_id["L05_a"]["adjusted_ratio"], 0.8333, places=3)
        self.assertEqual(by_id["L15"]["expected_word_count"], 8)
        self.assertAlmostEqual(by_id["L15"]["adjusted_ratio"], 0.875, places=3)
        self.assertEqual(by_id["L01"]["review_warnings"], [])
        self.assertEqual(by_id["L19"]["review_warnings"], [])

        # Consistency check with archived M1.3 CSV line order if baseline CSV exists
        baseline_csv = Path(r"C:\Users\shpa\yt-shorts-engine-m12-baseline\baseline\m1_3_review\03_asr_line_review.csv")
        if baseline_csv.exists():
            with baseline_csv.open("r", encoding="utf-8") as fh:
                csv_rows = list(csv.DictReader(fh))
            self.assertEqual([r["Line ID"] for r in csv_rows], line_ids)


if __name__ == "__main__":
    unittest.main()
