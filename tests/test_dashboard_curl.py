import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dashboard"))

import server  # noqa: E402


class CurlTest(unittest.TestCase):
    def test_device_action_curl_is_runnable(self):
        body = {"devices": [{"id": "lamp-1",
                             "actions": [{"type": "devices.capabilities.on_off",
                                          "state": {"instance": "on", "value": True}}]}]}
        curl = server.curl_for("POST", "/v1.0/devices/actions", body)
        lines = curl.splitlines()
        self.assertTrue(lines[0].startswith("curl -X POST"))
        self.assertIn("'https://api.iot.yandex.net/v1.0/devices/actions'", lines[0])
        # header lines must continue the command; the -d line opens a quoted
        # JSON body that spans several lines, so it needs no backslash
        body_start = next(index for index, line in enumerate(lines) if "-d '" in line)
        for line in lines[:body_start]:
            self.assertTrue(line.endswith(" \\"), f"missing continuation: {line!r}")
        self.assertTrue(lines[body_start].startswith("  -d '"))
        self.assertTrue(lines[-1].endswith("}'"))
        self.assertIn('"value": true', curl)

    def test_scenario_curl_has_no_body(self):
        curl = server.curl_for("POST", "/v1.0/scenarios/sc-1/actions")
        self.assertNotIn("Content-Type", curl)
        self.assertNotIn("-d ", curl)
        self.assertEqual(len(curl.splitlines()), 2)

    def test_single_quotes_escaped(self):
        curl = server.curl_for("POST", "/v1.0/x", {"name": "it's"})
        self.assertIn("it'\\''s", curl)


if __name__ == "__main__":
    unittest.main()
