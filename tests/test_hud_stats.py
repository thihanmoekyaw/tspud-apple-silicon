from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from hud_stats import parse, report, skip_seconds  # noqa: E402


def line(first: int, *intervals: float) -> str:
    return f"x metal-HUD: {first},1,2," + ",".join(f"{ms},4" for ms in intervals) + "\n"


class HudStatsTest(unittest.TestCase):
    def test_known_numbers(self) -> None:
        text = report(parse(line(1, *[10.0] * 199, 100.0)).frames)
        self.assertIn("average fps    95.7", text)
        self.assertIn("1% low fps     18.2 (slowest 2 frames)", text)
        self.assertIn("hitches        1 ", text)

    def test_repeated_line_counts_once(self) -> None:
        self.assertEqual(len(parse(line(1, 10, 10) * 2 + line(3, 10)).frames), 3)

    def test_second_session_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "more than one session"):
            parse(line(1, 10, 10) + line(3, 10, 10) + line(1, 20, 20))

    def test_gap_is_reported(self) -> None:
        self.assertEqual(len(parse(line(1, 10) + line(100, 10)).warnings), 1)

    def test_small_numbering_drift_is_normal(self) -> None:
        session = parse(line(204, *[8.0] * 98) + line(292, *[8.0] * 98) + line(401, 8))
        self.assertEqual((len(session.frames), session.warnings), (197, []))

    def test_large_overlap_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "overlap"):
            parse(line(1, *[8.0] * 98) + line(2, *[8.0] * 98))

    def test_cut_off_last_line_is_dropped(self) -> None:
        session = parse(line(1, 10, 10) + "metal-HUD: 3,1,2,10")
        self.assertEqual((len(session.frames), len(session.warnings)), (2, 1))

    def test_bad_values_are_refused(self) -> None:
        for bad in ("1,1,2,nan,4", "1,1,2,-10,4", "1,1,2,10,,20,4", "1,1,2,10"):
            with self.subTest(bad), self.assertRaises(ValueError):
                parse(f"metal-HUD: {bad}\n" + line(9, 10))

    def test_redacted_and_empty_logs_are_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "redacted"):
            parse("metal-HUD: 1,2,3<private>")
        with self.assertRaisesRegex(ValueError, "no frames"):
            report(parse("nothing").frames)

    def test_skip_keeps_frames_from_the_boundary(self) -> None:
        self.assertEqual(len(skip_seconds(parse(line(1, *[10.0] * 10)).frames, 0.03)), 7)


if __name__ == "__main__":
    unittest.main()
