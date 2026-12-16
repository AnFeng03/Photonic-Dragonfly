import unittest

from prepare_electrical_case import (
    PORT_RATE_GBPS,
    select_rails_and_link_rate,
)


class ElectricalCasePreparationTests(unittest.TestCase):
    def test_auto_rails_are_resolved_before_link_rate_calculation(self):
        rails, link_rate_gbps = select_rails_and_link_rate(
            "auto",
            target_power_kw=25.0,
            gpus=1024,
            switch_ports_per_rail=4000,
        )

        self.assertIsInstance(rails, int)
        self.assertGreater(rails, 0)
        self.assertEqual(link_rate_gbps, PORT_RATE_GBPS * rails)

    def test_explicit_rail_count_is_preserved(self):
        rails, link_rate_gbps = select_rails_and_link_rate(
            3,
            target_power_kw=25.0,
            gpus=1024,
            switch_ports_per_rail=4000,
        )

        self.assertEqual(rails, 3)
        self.assertEqual(link_rate_gbps, 2400)


if __name__ == "__main__":
    unittest.main()
