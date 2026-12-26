import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dashboard"))

import rules  # noqa: E402

STATE = {
    "devices": [
        {
            "id": "sensor-1",
            "name": "Датчик климата",
            "properties": [
                {"parameters": {"instance": "temperature"},
                 "state": {"instance": "temperature", "value": 30.35}},
                {"parameters": {"instance": "humidity"},
                 "state": {"instance": "humidity", "value": 47.4}},
            ],
            "capabilities": [],
        },
        {
            "id": "lamp-1",
            "name": "Лампа кухня",
            "properties": [],
            "capabilities": [
                {"type": "devices.capabilities.on_off",
                 "parameters": {}, "state": {"instance": "on", "value": True}},
            ],
        },
    ],
}


def sensor_rule(**overrides):
    payload = {
        "name": "Правило",
        "enabled": True,
        "cooldown_minutes": 30,
        "condition": {"type": "sensor", "device_id": "sensor-1",
                      "instance": "temperature", "op": ">=", "value": 28},
        "actions": [{"device_id": "lamp-1", "instance": "on", "value": True}],
    }
    payload.update(overrides)
    return rules.normalize_rule(payload)


class EvaluateTest(unittest.TestCase):
    def test_sensor_threshold_true(self):
        verdict = rules.evaluate(sensor_rule(), STATE)
        self.assertTrue(verdict["matched"])
        self.assertIn("30.35", verdict["detail"])

    def test_sensor_threshold_false(self):
        rule = sensor_rule(condition={"type": "sensor", "device_id": "sensor-1",
                                      "instance": "temperature", "op": ">=", "value": 40})
        self.assertFalse(rules.evaluate(rule, STATE)["matched"])

    def test_all_operators(self):
        for op, threshold, expected in [(">", 30, True), ("<", 30, False),
                                        ("<=", 30.35, True), ("==", 30.35, True),
                                        ("!=", 30.35, False)]:
            rule = sensor_rule(condition={"type": "sensor", "device_id": "sensor-1",
                                          "instance": "temperature", "op": op,
                                          "value": threshold})
            self.assertEqual(rules.evaluate(rule, STATE)["matched"], expected, op)

    def test_missing_device_is_not_matched(self):
        rule = sensor_rule(condition={"type": "sensor", "device_id": "nope",
                                      "instance": "temperature", "op": ">=", "value": 0})
        verdict = rules.evaluate(rule, STATE)
        self.assertFalse(verdict["matched"])
        self.assertIn("недоступно", verdict["detail"])

    def test_schedule_matches_minute(self):
        rule = sensor_rule(condition={"type": "schedule"})
        rule["schedule"] = {"time": "09:00", "days": ["monday"], "tz": "Europe/Moscow"}
        now = datetime(2026, 12, 28, 9, 0)  # a Monday
        self.assertTrue(rules.evaluate(rule, STATE, now)["matched"])
        later = datetime(2026, 12, 28, 9, 5)
        self.assertFalse(rules.evaluate(rule, STATE, later)["matched"])

    def test_schedule_wrong_day(self):
        rule = sensor_rule(condition={"type": "schedule"})
        rule["schedule"] = {"time": "09:00", "days": ["sunday"], "tz": "Europe/Moscow"}
        now = datetime(2026, 12, 28, 9, 0)  # Monday
        self.assertFalse(rules.evaluate(rule, STATE, now)["matched"])


class ShouldFireTest(unittest.TestCase):
    def test_disabled_rule_never_fires(self):
        rule = sensor_rule(enabled=False)
        self.assertFalse(rules.should_fire(rule, STATE)["fire"])

    def test_no_actions_never_fires(self):
        rule = sensor_rule(actions=[])
        self.assertFalse(rules.should_fire(rule, STATE)["fire"])

    def test_cooldown_blocks(self):
        rule = sensor_rule(cooldown_minutes=30)
        rule["last_fired"] = __import__("time").time() - 60
        decision = rules.should_fire(rule, STATE)
        self.assertFalse(decision["fire"])
        self.assertIn("пауза", decision["reason"])

    def test_cooldown_expired(self):
        rule = sensor_rule(cooldown_minutes=30)
        rule["last_fired"] = __import__("time").time() - 60 * 31
        self.assertTrue(rules.should_fire(rule, STATE)["fire"])


class NormalizeTest(unittest.TestCase):
    def test_coerces_values(self):
        rule = rules.normalize_rule({"name": "  Тест  ", "enabled": "yes",
                                     "cooldown_minutes": "5",
                                     "condition": {"value": "21.5", "op": "??"}})
        self.assertEqual(rule["name"], "Тест")
        self.assertTrue(rule["enabled"])
        self.assertEqual(rule["cooldown_minutes"], 5)
        self.assertEqual(rule["condition"]["value"], 21.5)
        self.assertEqual(rule["condition"]["op"], ">=")

    def test_drops_incomplete_actions(self):
        rule = rules.normalize_rule({"actions": [{"device_id": "x"}, {"instance": "on"},
                                                 {"device_id": "y", "instance": "on"}]})
        self.assertEqual(len(rule["actions"]), 1)
        self.assertEqual(rule["actions"][0]["device_id"], "y")

    def test_bad_days_fall_back_to_all(self):
        rule = rules.normalize_rule({"schedule": {"days": ["funday"]}})
        self.assertEqual(len(rule["schedule"]["days"]), 7)

    def test_keeps_id_on_edit(self):
        existing = rules.normalize_rule({"name": "Старое"})
        updated = rules.normalize_rule({"name": "Новое"}, existing)
        self.assertEqual(updated["id"], existing["id"])


class StorageTest(unittest.TestCase):
    def setUp(self):
        self.original = rules.RULES_PATH
        self.tmp = Path(tempfile.mkdtemp()) / "rules.json"
        rules.RULES_PATH = self.tmp

    def tearDown(self):
        rules.RULES_PATH = self.original

    def test_roundtrip(self):
        rules.save_rules([sensor_rule()])
        loaded = rules.load_rules()
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0]["name"], "Правило")

    def test_missing_file(self):
        self.assertEqual(rules.load_rules(), [])

    def test_corrupt_file(self):
        self.tmp.write_text("{not json", encoding="utf-8")
        self.assertEqual(rules.load_rules(), [])


class ActionObjectTest(unittest.TestCase):
    def test_builds_api_payload(self):
        rule = sensor_rule()
        payload = rules.build_action_objects(rule)
        self.assertEqual(payload[0]["id"], "lamp-1")
        self.assertEqual(payload[0]["actions"][0],
                         {"type": "devices.capabilities.on_off",
                          "state": {"instance": "on", "value": True}})


if __name__ == "__main__":
    unittest.main()
