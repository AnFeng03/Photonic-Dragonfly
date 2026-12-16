import math
import unittest

import optical_dragonfly_sim as optical


class DragonflyTopologyTests(unittest.TestCase):
    def test_single_switch_path_bypasses_unneeded_booster(self):
        result = optical.simulate(
            optical.NetworkConfig(
                gpus=16,
                memory=0,
                radix=32,
                planes=16,
                p=16,
                a=1,
                h=0,
            )
        )

        self.assertTrue(result["optical"]["link_closes_for_all_pairs"])
        self.assertGreater(result["optical"]["worst_case_margin_db"], 0)
        self.assertTrue(
            math.isnan(result["optical"]["booster_total_needed_dbm"])
        )
        self.assertEqual(result["optical"]["booster_electrical_w"], 0)

    def test_saturated_global_degree_builds_unique_intergroup_links(self):
        design = optical.DragonflyDesign(p=32, a=2, h=30, g=16)
        local, global_links = optical.build_topology(design)

        self.assertEqual(len(local), 16)
        self.assertEqual(len(global_links), 480)
        self.assertEqual(len({tuple(sorted(edge)) for edge in global_links}), 480)

        global_degree = [0] * design.switches
        for src, dst in global_links:
            global_degree[src] += 1
            global_degree[dst] += 1
        self.assertEqual(global_degree, [30] * design.switches)

    def test_multi_router_radix64_topology_closes(self):
        result = optical.simulate(
            optical.NetworkConfig(
                gpus=1024,
                memory=0,
                radix=64,
                planes=16,
                p=32,
                a=2,
                h=30,
            )
        )

        self.assertTrue(result["feasible_topology"])
        self.assertTrue(result["optical"]["link_closes_for_all_pairs"])
        self.assertEqual(result["optical"]["worst_case_crossings"], 2)

    def test_original_requested_shape_remains_buildable(self):
        result = optical.simulate(
            optical.NetworkConfig(
                gpus=1024,
                memory=0,
                radix=64,
                planes=16,
                p=4,
                a=8,
                h=4,
            )
        )

        self.assertTrue(result["feasible_topology"])
        self.assertFalse(result["optical"]["link_closes_for_all_pairs"])


if __name__ == "__main__":
    unittest.main()
