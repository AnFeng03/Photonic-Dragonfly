import json
import tempfile
import unittest
from pathlib import Path

from analyze_sensitivity import find_crossover, load_case, parse_completions


class SensitivityAnalysisTests(unittest.TestCase):
    @staticmethod
    def write_completion_log(path: Path, first_cycle: int) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "".join(
                f"sys[{rank}] finished, {first_cycle + rank} cycles\n"
                for rank in range(1024)
            ),
            encoding="utf-8",
        )

    def test_completion_parser_requires_all_1024_ranks(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            log_path = Path(temp_dir) / "complete.log"
            log_path.write_text(
                "".join(
                    f"sys[{rank}] finished, {rank + 1} cycles\n"
                    for rank in range(1024)
                ),
                encoding="utf-8",
            )

            completions = parse_completions(log_path)

            self.assertEqual(len(completions), 1024)
            self.assertEqual(completions[1023], 1024)

    def test_completion_parser_rejects_incomplete_run(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            log_path = Path(temp_dir) / "incomplete.log"
            log_path.write_text("sys[0] finished, 12 cycles\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "all 1,024 ranks"):
                parse_completions(log_path)

    def test_crossover_detection_reports_changed_winner(self):
        records = [
            {
                "optical_transceiver_energy_fj_per_bit": 259,
                "link_rate_scale": 0.125,
                "photonic_speedup_vs_electrical": 0.8,
                "faster_fabric": "electrical",
            },
            {
                "optical_transceiver_energy_fj_per_bit": 259,
                "link_rate_scale": 0.25,
                "photonic_speedup_vs_electrical": 1.2,
                "faster_fabric": "photonic",
            },
            {
                "optical_transceiver_energy_fj_per_bit": 5000,
                "link_rate_scale": 0.125,
                "photonic_speedup_vs_electrical": 0.7,
                "faster_fabric": "electrical",
            },
            {
                "optical_transceiver_energy_fj_per_bit": 5000,
                "link_rate_scale": 0.25,
                "photonic_speedup_vs_electrical": 0.9,
                "faster_fabric": "electrical",
            },
        ]

        rate_crossovers = find_crossover(
            records,
            "link_rate_scale",
            "optical_transceiver_energy_fj_per_bit",
        )
        energy_crossovers = find_crossover(
            records,
            "optical_transceiver_energy_fj_per_bit",
            "link_rate_scale",
        )

        self.assertEqual(len(rate_crossovers), 1)
        self.assertIn("changes between", rate_crossovers[0])
        self.assertEqual(len(energy_crossovers), 1)

    def test_load_case_checks_reports_and_uses_slowest_rank_completion(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            results_root = Path(temp_dir)
            case_dir = results_root / "rate_0125_energy_0259"
            photonic_dir = case_dir / "photonic"
            electrical_dir = case_dir / "electrical"
            (photonic_dir / "config/ns3").mkdir(parents=True)
            (electrical_dir / "ns3").mkdir(parents=True)
            (photonic_dir / "config/ns3/physical_report.json").write_text(
                json.dumps(
                    {
                        "sensitivity_scales": {"link_rate": 0.125},
                        "link_rate_gbps": 1152,
                    }
                ),
                encoding="utf-8",
            )
            (electrical_dir / "ns3/electrical_report.json").write_text(
                json.dumps(
                    {
                        "photonic_power_sensitivity": {
                            "link_rate_scale": 0.125,
                            "optical_transceiver_energy_fj_per_bit": 259,
                        },
                        "power_estimate": {
                            "photonic_reference_power_kw": 20.0,
                            "total_power_kw": 21.0,
                            "difference_from_photonic_percent": 5.0,
                        },
                        "rails": 2,
                    }
                ),
                encoding="utf-8",
            )
            self.write_completion_log(
                photonic_dir / "ns3/sensitivity_rate_0125_energy_0259_photonic.log",
                1000,
            )
            self.write_completion_log(
                electrical_dir
                / "ns3/sensitivity_rate_0125_energy_0259_electrical.log",
                2000,
            )

            record = load_case(results_root, "0125", 0.125, 259)

            self.assertEqual(record["photonic_e2e_iteration_cycles"], 2023)
            self.assertEqual(record["electrical_e2e_iteration_cycles"], 3023)
            self.assertEqual(record["faster_fabric"], "photonic")
            self.assertEqual(record["electrical_rails"], 2)


if __name__ == "__main__":
    unittest.main()
