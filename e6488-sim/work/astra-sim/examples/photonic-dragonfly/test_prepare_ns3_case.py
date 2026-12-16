import tempfile
import unittest
from pathlib import Path

from prepare_ns3_case import (
    apply_sensitivity_overrides,
    optical,
    write_topology,
)
from prepare_electrical_case import (
    estimate_photonic_power_kw,
    estimate_electrical_power_kw,
    select_power_matched_rails,
)


class PrepareNs3TopologyTests(unittest.TestCase):
    def test_sensitivity_overrides_scale_rate_and_global_delay(self):
        rate, delay = apply_sensitivity_overrides(
            9216,
            0.00015,
            link_rate_scale=0.75,
            global_delay_scale=1.25,
        )

        self.assertEqual(rate, 6912)
        self.assertAlmostEqual(delay, 0.0001875)

    def test_sensitivity_overrides_reject_nonpositive_scales(self):
        with self.assertRaisesRegex(ValueError, "greater than zero"):
            apply_sensitivity_overrides(
                9216,
                0.00015,
                link_rate_scale=0.0,
                global_delay_scale=1.0,
            )

    def write_design(self, design):
        with tempfile.TemporaryDirectory() as temp_dir:
            return write_topology(
                Path(temp_dir) / "topology.txt",
                gpus=1024,
                design=design,
                link_rate_gbps=9216,
                endpoint_delay_ms=1e-5,
                local_delay_ms=1.5e-5,
                global_delay_ms=1.5e-4,
            )

    def test_multi_router_radix64_topology_is_writer_compatible(self):
        design = optical.DragonflyDesign(p=32, a=2, h=30, g=16)

        counts = self.write_design(design)

        self.assertEqual(counts["switches"], 32)
        self.assertEqual(counts["local_switch_links"], 16)
        self.assertEqual(counts["global_switch_links"], 480)
        self.assertEqual(counts["physical_links"], 1520)

    def test_a16_radix64_topology_closes_and_is_writer_compatible(self):
        design = optical.DragonflyDesign(p=32, a=16, h=16, g=2)
        model = optical.simulate(
            optical.NetworkConfig(
                gpus=1024,
                memory=0,
                radix=64,
                planes=16,
                p=32,
                a=16,
                h=16,
            )
        )

        counts = self.write_design(design)

        self.assertTrue(model["optical"]["link_closes_for_all_pairs"])
        self.assertAlmostEqual(
            model["optical"]["worst_case_margin_db"], 0.0, places=3
        )
        self.assertEqual(model["optical"]["worst_case_crossings"], 2)
        self.assertEqual(model["bandwidth"]["per_endpoint_gbps"], 9216.0)
        self.assertEqual(counts["switches"], 32)
        self.assertEqual(counts["local_switch_links"], 240)
        self.assertEqual(counts["global_switch_links"], 256)
        self.assertEqual(counts["physical_links"], 1520)

    def test_parallel_global_links_are_rejected_by_astra_writer(self):
        design = optical.DragonflyDesign(p=32, a=2, h=31, g=16)

        with self.assertRaisesRegex(ValueError, "parallel switch links"):
            self.write_design(design)

    def test_original_radix64_budget_exceeds_booster_rating(self):
        model = optical.simulate(
            optical.NetworkConfig(
                gpus=1024,
                memory=0,
                radix=64,
                planes=16,
                p=4,
                a=8,
                h=4,
                source=optical.CombSource(
                    fibers_per_comb=1,
                    split_margin_db=0.0,
                ),
            )
        )

        self.assertFalse(model["optical"]["link_closes_for_all_pairs"])
        self.assertGreater(model["optical"]["booster_total_needed_dbm"], 23.0)

    def test_photonic_power_estimate_uses_new_per_fiber_source_model(self):
        model = optical.simulate(
            optical.NetworkConfig(
                gpus=1024,
                memory=0,
                radix=64,
                planes=16,
                p=32,
                a=2,
                h=30,
                source=optical.CombSource(
                    fibers_per_comb=1,
                    split_margin_db=0.0,
                ),
            )
        )
        power = estimate_photonic_power_kw(model, gpus=1024, planes=16)
        design = optical.DragonflyDesign(p=32, a=2, h=30, g=16)
        local, global_links = optical.build_topology(design)
        switch_ports_per_rail = 1024 + 2 * (len(local) + len(global_links))
        rails = select_power_matched_rails(
            power["total_power_kw"],
            1024,
            switch_ports_per_rail,
        )

        self.assertEqual(rails, 2)
        self.assertGreater(power["source_power_kw"], 0)
        self.assertGreater(power["switch_tuning_power_kw"], 0)

    def test_sensitivity_energy_changes_power_matched_electrical_rails(self):
        model = optical.simulate(
            optical.NetworkConfig(
                gpus=1024,
                memory=0,
                radix=64,
                planes=16,
                p=32,
                a=16,
                h=16,
            )
        )
        power = estimate_photonic_power_kw(
            model,
            gpus=1024,
            planes=16,
            link_rate_scale=0.25,
            transceiver_energy_fj_per_bit=5000,
        )
        design = optical.DragonflyDesign(p=32, a=16, h=16, g=2)
        local, global_links = optical.build_topology(design)
        switch_ports_per_rail = 1024 + 2 * (len(local) + len(global_links))
        rails = select_power_matched_rails(
            power["total_power_kw"],
            1024,
            switch_ports_per_rail,
        )

        self.assertEqual(rails, 3)
        self.assertLess(
            abs(
                estimate_electrical_power_kw(
                    1024, switch_ports_per_rail, rails
                )["total_power_kw"]
                - power["total_power_kw"]
            ),
            abs(
                estimate_electrical_power_kw(
                    1024, switch_ports_per_rail, rails - 1
                )["total_power_kw"]
                - power["total_power_kw"]
            ),
        )


if __name__ == "__main__":
    unittest.main()
