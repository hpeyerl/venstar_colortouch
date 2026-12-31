"""Regression tests for front-panel Away changes between client polls."""

import unittest
from unittest.mock import Mock, call
from urllib.parse import parse_qsl

from venstarcolortouch import VenstarColorTouch


class AwayTests(unittest.TestCase):
    def setUp(self):
        self.client = VenstarColorTouch("thermostat.invalid", timeout=1)
        self.client._type = "residential"
        self.device = {"away": 0, "schedule": 1}
        self.client.update_info = Mock(side_effect=self.refresh)
        self.client._request = Mock(side_effect=self.write)
        self.refresh()

    def refresh(self):
        self.client.away = self.device["away"]
        self.client.schedule = self.device["schedule"]
        return True

    def write(self, path, data):
        self.assertEqual(path, "/settings")
        for key, value in parse_qsl(data):
            self.device[key] = int(value)
        return Mock(json=Mock(return_value={"success": True}))

    def test_home_after_manual_away_preserves_schedule(self):
        for schedule in (0, 1):
            with self.subTest(schedule=schedule):
                self.device.update(away=1, schedule=schedule)
                self.refresh()
                self.client._request.reset_mock()
                self.assertTrue(self.client.set_away(self.client.AWAY_HOME))
                self.client._request.assert_called_once_with("/settings", "away=0")
                self.assertEqual(self.device, {"away": 0, "schedule": schedule})
                self.assertEqual(self.client.away, 0)
                self.assertEqual(self.client.schedule, schedule)

    def test_home_after_manual_away_before_next_poll(self):
        self.device["away"] = 1  # Client still believes it is Home.
        self.assertTrue(self.client.set_away(self.client.AWAY_HOME))
        self.client._request.assert_called_once_with("/settings", "away=0")
        self.assertEqual(self.device, {"away": 0, "schedule": 1})

    def test_entering_away_still_disables_schedule_first(self):
        self.assertTrue(self.client.set_away(self.client.AWAY_AWAY))
        self.assertEqual(self.client._request.call_args_list, [
            call("/settings", "schedule=0"),
            call("/settings", "away=1"),
        ])
        self.assertEqual(self.device, {"away": 1, "schedule": 0})

    def test_string_home_preserves_schedule(self):
        self.device["away"] = 1
        self.refresh()
        self.assertTrue(self.client.set_away("0"))
        self.client._request.assert_called_once_with("/settings", "away=0")

    def test_invalid_away_does_not_change_schedule(self):
        self.assertFalse(self.client.set_away(2))
        self.client._request.assert_not_called()

    def test_failed_schedule_change_stops_away_request(self):
        self.client._request = Mock(return_value=False)
        self.assertFalse(self.client.set_away(self.client.AWAY_AWAY))
        self.client._request.assert_called_once_with("/settings", "schedule=0")

    def test_already_home_does_not_write(self):
        self.assertTrue(self.client.set_away(self.client.AWAY_HOME))
        self.client._request.assert_not_called()

    def test_failed_refresh_does_not_write(self):
        self.client.update_info = Mock(return_value=False)
        self.assertFalse(self.client.set_away(self.client.AWAY_AWAY))
        self.client._request.assert_not_called()

    def test_failed_home_request_does_not_change_cached_away(self):
        self.device.update(away=1, schedule=0)
        self.refresh()
        self.client._request = Mock(return_value=False)
        self.assertFalse(self.client.set_away(self.client.AWAY_HOME))
        self.assertEqual(self.client.away, 1)

    def test_stale_readback_allows_schedule_change_after_home(self):
        self.device.update(away=1, schedule=1)
        self.refresh()

        def refresh_with_one_stale_reply():
            if self.client.update_info.call_count == 2:
                self.client.away = 1
                return True
            return self.refresh()

        self.client.update_info.side_effect = refresh_with_one_stale_reply
        self.assertTrue(self.client.set_away(self.client.AWAY_HOME))
        self.assertEqual(self.client.update_info.call_count, 2)
        self.assertEqual(self.client.away, 0)
        self.assertTrue(self.client.set_schedule(0))
        self.assertEqual(self.client._request.call_args_list, [
            call("/settings", "away=0"),
            call("/settings", "schedule=0"),
        ])

    def test_failed_readback_preserves_acknowledged_home(self):
        self.device.update(away=1, schedule=1)
        self.refresh()
        self.client.update_info.side_effect = [True, False]
        self.assertTrue(self.client.set_away(self.client.AWAY_HOME))
        self.assertEqual(self.client.update_info.call_count, 2)
        self.assertEqual(self.client.away, 0)
        self.client._request.assert_called_once_with("/settings", "away=0")


if __name__ == "__main__":
    unittest.main()
