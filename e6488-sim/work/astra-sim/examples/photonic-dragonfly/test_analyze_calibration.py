import tempfile
import unittest
from pathlib import Path

from analyze_calibration import compare_reference, parse_completions


class AnalyticalCalibrationTests(unittest.TestCase):
    def test_parser_reads_documented_completion_format(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            log_path = Path(temp_dir) / "ring.log"
            log_path.write_text(
                "sys[0] finished, 64440 cycles\n"
                "sys[1] finished, 64440 cycles\n",
                encoding="utf-8",
            )

            self.assertEqual(
                parse_completions(log_path),
                {0: 64440, 1: 64440},
            )

    def test_reference_check_accepts_one_percent_and_rejects_more(self):
        within_tolerance = compare_reference("case", 10000, 10100)
        outside_tolerance = compare_reference("case", 10000, 10101)

        self.assertTrue(within_tolerance["within_1_percent"])
        self.assertFalse(outside_tolerance["within_1_percent"])
        self.assertAlmostEqual(outside_tolerance["error_percent"], 1.01)


if __name__ == "__main__":
    unittest.main()
