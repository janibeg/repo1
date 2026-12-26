import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dashboard"))

import commands  # noqa: E402

STATE = {
    "rooms": [
        {"id": "room-kitchen", "name": "Кухня"},
        {"id": "room-bedroom", "name": "Спальня"},
        {"id": "room-hall", "name": "Зал"},
    ],
    "devices": [
        {
            "id": "lamp-kitchen", "name": "Лампа кухня", "type": "devices.types.light",
            "room_id": "room-kitchen", "room": "Кухня", "online": "online",
            "capabilities": [
                {"type": "devices.capabilities.on_off",
                 "parameters": {"split": False}, "state": {"instance": "on", "value": True}},
                {"type": "devices.capabilities.range",
                 "parameters": {"instance": "brightness", "range": {"min": 1, "max": 100}},
                 "state": {"instance": "brightness", "value": 100}},
                {"type": "devices.capabilities.color_setting",
                 "parameters": {"temperature_k": {"min": 2700, "max": 6500}},
                 "state": {"instance": "temperature_k", "value": 4500}},
            ],
            "properties": [],
        },
        {
            "id": "strip-hall", "name": "Лента лайт", "type": "devices.types.light",
            "room_id": "room-hall", "room": "Зал", "online": "online",
            "capabilities": [
                {"type": "devices.capabilities.on_off", "parameters": {},
                 "state": {"instance": "on", "value": True}},
                {"type": "devices.capabilities.color_setting",
                 "parameters": {"color_model": "hsv"},
                 "state": {"instance": "hsv", "value": {"h": 325, "s": 96, "v": 100}}},
            ],
            "properties": [],
        },
        {
            "id": "ac-kitchen", "name": "Кондиционер", "type": "devices.types.thermostat.ac",
            "room_id": "room-kitchen", "room": "Кухня", "online": "online",
            "capabilities": [
                {"type": "devices.capabilities.on_off", "parameters": {},
                 "state": {"instance": "on", "value": False}},
                {"type": "devices.capabilities.range",
                 "parameters": {"instance": "temperature", "range": {"min": 18, "max": 30}},
                 "state": {"instance": "temperature", "value": 22}},
                {"type": "devices.capabilities.mode",
                 "parameters": {"instance": "thermostat",
                                "modes": [{"value": "heat"}, {"value": "cool"}]},
                 "state": {"instance": "thermostat", "value": "cool"}},
                {"type": "devices.capabilities.mode",
                 "parameters": {"instance": "fan_speed",
                                "modes": [{"value": "low"}, {"value": "high"}]},
                 "state": {"instance": "fan_speed", "value": "low"}},
            ],
            "properties": [],
        },
        {
            "id": "switch-bedroom", "name": "Спальня свет", "type": "devices.types.switch",
            "room_id": "room-bedroom", "room": "Спальня", "online": "offline",
            "capabilities": [
                {"type": "devices.capabilities.on_off", "parameters": {},
                 "state": {"instance": "on", "value": False}},
            ],
            "properties": [],
        },
        {
            "id": "tv-kitchen", "name": "Телевизор", "type": "devices.types.media_device.tv",
            "room_id": "room-kitchen", "room": "Кухня", "online": "online",
            "capabilities": [
                {"type": "devices.capabilities.on_off", "parameters": {},
                 "state": {"instance": "on", "value": True}},
                {"type": "devices.capabilities.range",
                 "parameters": {"instance": "volume"},
                 "state": {"instance": "volume", "value": 20}},
            ],
            "properties": [],
        },
        {
            "id": "sensor-kitchen", "name": "Датчик климата", "type": "devices.types.sensor.climate",
            "room_id": "room-kitchen", "room": "Кухня", "online": "online",
            "capabilities": [],
            "properties": [
                {"type": "devices.properties.float",
                 "parameters": {"instance": "temperature", "unit": "unit.temperature.celsius"},
                 "state": {"instance": "temperature", "value": 30.35}},
            ],
        },
    ],
    "scenarios": [
        {"id": "sc-summer", "name": "Лето", "is_active": True},
        {"id": "sc-old", "name": "Старый", "is_active": False},
    ],
}


def names(plan):
    return [device["id"] for device in plan.targets]


class ParseTest(unittest.TestCase):
    def test_on_by_room(self):
        plan = commands.parse_command("включи свет в спальне", STATE)
        self.assertEqual(plan.kind, "action")
        self.assertEqual(names(plan), ["switch-bedroom"])
        self.assertEqual(plan.actions, [{"instance": "on", "value": True}])

    def test_off_all(self):
        plan = commands.parse_command("выключи всё", STATE)
        self.assertEqual(plan.kind, "action")
        self.assertEqual(plan.actions, [{"instance": "on", "value": False}])
        self.assertIn("tv-kitchen", names(plan))
        self.assertNotIn("sensor-kitchen", names(plan))

    def test_exact_device_beats_type_word(self):
        plan = commands.parse_command("лампа кухня яркость 50", STATE)
        self.assertEqual(names(plan), ["lamp-kitchen"])
        self.assertEqual(plan.actions, [{"instance": "brightness", "value": 50}])

    def test_relative_brightness(self):
        plan = commands.parse_command("ярче на 20", STATE)
        self.assertEqual(plan.kind, "action")
        self.assertTrue(plan.actions[0]["relative"])
        self.assertEqual(plan.actions[0]["value"], 20)

    def test_ac_temperature(self):
        plan = commands.parse_command("кондиционер 22", STATE)
        self.assertEqual(names(plan), ["ac-kitchen"])
        self.assertEqual(plan.actions, [{"instance": "temperature", "value": 22}])

    def test_mode_word(self):
        plan = commands.parse_command("кондиционер тепло", STATE)
        self.assertEqual(plan.actions, [{"instance": "thermostat", "value": "heat"}])

    def test_color_falls_back_to_hsv(self):
        plan = commands.parse_command("цвет лента синий", STATE)
        self.assertEqual(names(plan), ["strip-hall"])
        self.assertEqual(plan.actions[0]["instance"], "hsv")
        self.assertEqual(plan.actions[0]["value"], {"h": 240, "s": 100, "v": 100})

    def test_color_falls_back_to_temperature(self):
        plan = commands.parse_command("цвет лампа красный", STATE)
        self.assertEqual(names(plan), ["lamp-kitchen"])
        self.assertEqual(plan.actions[0]["instance"], "temperature_k")

    def test_scenario(self):
        plan = commands.parse_command("запусти Лето", STATE)
        self.assertEqual(plan.kind, "scenario")
        self.assertEqual(plan.scenario["id"], "sc-summer")

    def test_unknown_device(self):
        plan = commands.parse_command("включи космический корабль", STATE)
        self.assertEqual(plan.kind, "error")

    def test_help(self):
        self.assertEqual(commands.parse_command("помощь", STATE).kind, "help")

    def test_room_not_matched_for_device_names(self):
        plan = commands.parse_command("выключи свет на кухне", STATE)
        self.assertEqual(set(names(plan)), {"lamp-kitchen"})


if __name__ == "__main__":
    unittest.main()
