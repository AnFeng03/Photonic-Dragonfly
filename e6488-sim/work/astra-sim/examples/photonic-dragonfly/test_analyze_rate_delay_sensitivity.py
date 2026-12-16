import unittest
from pathlib import Path
from unittest.mock import patch

from analyze_rate_delay_sensitivity import (
    DELAY_LEVELS,
    RATE_LEVELS,
    crossover_summaries,
    load_sweep_records,
)


class RateDelaySensitivityTests(unittest.TestCase):
    def test_detects_winner_change_across_link_rate(self):
        records = []
        for delay_index, (_, delay) in enumerate(DELAY_LEVELS):
            for rate_index, (_, rate) in enumerate(RATE_LEVELS):
                speedup = 0.8 + 0.3 * rate_index - 0.3 * delay_index
                records.append(
                    {
                        "global_delay_scale": delay,
                        "link_rate_scale": rate,
                        "photonic_speedup_vs_electrical": speedup,
                        "faster_fabric": (
                            "photonic" if speedup > 1.0 else "electrical"
                        ),
                    }
                )

        crossovers = crossover_summaries(records)

        self.assertGreaterEqual(len(crossovers), len(DELAY_LEVELS))
        self.assertTrue(any("global_delay_scale=" in item for item in crossovers))
        self.assertTrue(any("link_rate_scale=" in item for item in crossovers))

    def test_reports_no_crossover_when_winner_is_stable(self):
        records = [
            {
                "global_delay_scale": delay,
                "link_rate_scale": rate,
                "photonic_speedup_vs_electrical": 1.01,
                "faster_fabric": "photonic",
            }
            for _, delay in DELAY_LEVELS
            for _, rate in RATE_LEVELS
        ]

        self.assertEqual(crossover_summaries(records), [])

    @patch("analyze_rate_delay_sensitivity.load_case")
    def test_includes_optional_nominal_delay_refinement(self, load_case):
        load_case.side_effect = lambda *args: {
            "link_rate_scale": args[2],
            "global_delay_scale": args[4],
        }

        records = load_sweep_records(Path("results"), include_refinement=True)

        self.assertEqual(len(records), 5)
        self.assertIn(
            (0.12, 1.0),
            {
                (record["link_rate_scale"], record["global_delay_scale"])
                for record in records
            },
        )
        self.assertEqual(load_case.call_count, 5)

    def test_refined_point_updates_only_nominal_delay_interpolation(self):
        electrical_cycles = 52_686_240
        samples = (
            (1.0, 0.03125, 62_078_786),
            (1.0, 0.12, 52_257_147),
            (1.0, 0.125, 52_257_147),
            (10.0, 0.03125, 62_066_722),
            (10.0, 0.125, 52_253_583),
        )
        records = [
            {
                "global_delay_scale": delay,
                "link_rate_scale": rate,
                "photonic_speedup_vs_electrical": (
                    electrical_cycles / photonic_cycles
                ),
                "faster_fabric": (
                    "photonic"
                    if photonic_cycles < electrical_cycles
                    else "electrical"
                ),
            }
            for delay, rate, photonic_cycles in samples
        ]

        crossovers = crossover_summaries(records)

        self.assertEqual(len(crossovers), 2)
        self.assertIn("0.12", crossovers[0])
        self.assertIn("0.1154", crossovers[0])
        self.assertIn("0.125", crossovers[1])
        self.assertIn("0.1201", crossovers[1])


if __name__ == "__main__":
    unittest.main()
