import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from atelier.scene_rules import decide

W = {'DP-1': '/p/1'}


class SceneRulesTest(unittest.TestCase):
    def test_free_monitor_goes_live(self):
        d = decide(10.0, W, {'DP-1': False}, {}, frozenset(), False)
        self.assertEqual(d.live, {'DP-1'}); self.assertIsNone(d.wake_at)

    def test_covered_less_than_hold_stays_live(self):
        d = decide(14.9, W, {'DP-1': True}, {'DP-1': 10.0}, frozenset({'DP-1'}), False)
        self.assertEqual(d.live, {'DP-1'}); self.assertEqual(d.wake_at, 15.0)

    def test_covered_hold_reached_goes_still(self):
        d = decide(15.0, W, {'DP-1': True}, {'DP-1': 10.0}, frozenset({'DP-1'}), False)
        self.assertEqual(d.live, frozenset()); self.assertIsNone(d.wake_at)

    def test_first_cover_records_time(self):
        d = decide(20.0, W, {'DP-1': True}, {}, frozenset({'DP-1'}), False)
        self.assertEqual(d.covered_since, {'DP-1': 20.0}); self.assertEqual(d.wake_at, 25.0)

    def test_covered_and_off_stays_off(self):
        d = decide(30.0, W, {'DP-1': True}, {}, frozenset(), False)
        self.assertEqual(d.live, frozenset()); self.assertIsNone(d.wake_at)

    def test_wake_at_is_earliest_of_two_live_covered(self):
        wants = {'DP-1': '/p/1', 'DP-2': '/p/2'}
        d = decide(12.0, wants, {'DP-1': True, 'DP-2': True},
                   {'DP-1': 10.0, 'DP-2': 11.0}, frozenset({'DP-1', 'DP-2'}), False)
        self.assertEqual(d.live, {'DP-1', 'DP-2'}); self.assertEqual(d.wake_at, 15.0)

    def test_uncover_clears_timer(self):
        d = decide(12.0, W, {'DP-1': False}, {'DP-1': 10.0}, frozenset({'DP-1'}), False)
        self.assertEqual(d.covered_since, {}); self.assertEqual(d.live, {'DP-1'})

    def test_suspended_and_empty_want(self):
        self.assertEqual(decide(1.0, W, {'DP-1': False}, {}, frozenset(), True).live, frozenset())
        self.assertEqual(decide(1.0, {'DP-1': ''}, {'DP-1': False}, {}, frozenset(), False).live, frozenset())

    def test_disconnected_goes_still_immediately(self):
        self.assertEqual(decide(1.0, W, {}, {}, frozenset({'DP-1'}), False).live, frozenset())


if __name__ == '__main__':
    unittest.main()
