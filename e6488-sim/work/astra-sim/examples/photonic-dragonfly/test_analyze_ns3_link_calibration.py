import tempfile
import unittest
from pathlib import Path

from analyze_ns3_link_calibration import (
    parse_topology,
    predict_flow_fct_ns,
    read_flow_records,
    shortest_path,
)


class Ns3LinkCalibrationTests(unittest.TestCase):
    def test_prediction_uses_round_trip_latency_and_bottleneck_rate(self):
        path = [
            (9216.0, 0.000010),
            (9216.0, 0.000150),
            (9216.0, 0.000010),
        ]

        self.assertAlmostEqual(
            predict_flow_fct_ns(path, 8192),
            347.111111,
            places=6,
        )

    def test_topology_parser_finds_endpoint_path(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            topology_path = Path(temp_dir) / "topology.txt"
            topology_path.write_text(
                "4 2 3\n"
                "2 3\n"
                "0 2 9216Gbps 0.00001000ms 0\n"
                "1 3 9216Gbps 0.00001000ms 0\n"
                "2 3 9216Gbps 0.00015000ms 0\n",
                encoding="utf-8",
            )

            path = shortest_path(parse_topology(topology_path), 0, 1)

        self.assertEqual(len(path), 3)
        self.assertAlmostEqual(sum(delay for _, delay in path), 0.000170)

    def test_flow_parser_preserves_observed_and_analytical_times(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            flow_path = Path(temp_dir) / "flow_completion.txt"
            flow_path.write_text(
                "0b000001 0b000101 10000 100 8192 1010 350 347\n",
                encoding="utf-8",
            )

            records = read_flow_records(flow_path)

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["flow_bytes"], 8192)
        self.assertEqual(records[0]["observed_fct_ns"], 350)
        self.assertEqual(records[0]["reported_baseline_ns"], 347)


if __name__ == "__main__":
    unittest.main()
