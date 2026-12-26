import io
import json
import os
import sys
import threading
import unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import yandex_smart_home as cli  # noqa: E402

INFO = {
    "status": "ok",
    "request_id": "r-info",
    "households": [{"id": "h1", "name": "Квартира"}],
    "rooms": [{"id": "room-1", "name": "Гостиная"}],
    "groups": [{"id": "group-1", "name": "Свет гостиная"}],
    "devices": [
        {
            "id": "lamp-id-1",
            "name": "Лампа",
            "aliases": ["Свет в гостиной"],
            "type": "devices.types.light",
            "room": "room-1",
            "capabilities": [
                {"type": "devices.capabilities.on_off",
                 "state": {"instance": "on", "value": False}},
                {"type": "devices.capabilities.range",
                 "state": {"instance": "brightness", "value": 100}},
            ],
            "properties": [],
        },
        {
            "id": "sensor-1",
            "name": "Датчик температуры",
            "aliases": [],
            "type": "devices.types.sensor",
            "room": "room-1",
            "capabilities": [],
            "properties": [
                {"type": "devices.properties.float",
                 "state": {"instance": "temperature", "value": 22.5}}
            ],
        },
    ],
    "scenarios": [
        {"id": "sc-1", "name": "Уходим", "is_active": True},
        {"id": "sc-2", "name": "Старый", "is_active": False},
    ],
}


DEVICE_STATE = {"lamp-id-1": "online", "sensor-1": "offline"}


class Handler(BaseHTTPRequestHandler):
    received = []

    def log_message(self, *args):
        pass

    def _send(self, code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authorized(self):
        if self.headers.get("Authorization") != "Bearer test-token":
            self._send(401, {"status": "error", "message": "Unauthorized"})
            return False
        return True

    def do_GET(self):
        if not self._authorized():
            return
        if self.path == "/v1.0/user/info":
            return self._send(200, INFO)
        if self.path.startswith("/v1.0/devices/"):
            device_id = self.path.rsplit("/", 1)[-1]
            for device in INFO["devices"]:
                if device["id"] == device_id:
                    return self._send(200, {"status": "ok", "request_id": "r-dev",
                                            "state": DEVICE_STATE.get(device_id, "online"),
                                            **device})
            return self._send(404, {"status": "error", "message": "Устройство не найдено"})
        return self._send(404, {"status": "error", "message": "not found"})

    def do_POST(self):
        if not self._authorized():
            return
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        Handler.received.append((self.path, body))
        if self.path == "/v1.0/devices/actions":
            return self._send(200, {
                "status": "ok",
                "request_id": "r-actions",
                "devices": [
                    {"id": device["id"], "capabilities": [
                        {"type": action["type"],
                         "state": {"instance": action["state"]["instance"],
                                   "action_result": {"status": "DONE"}}}
                        for action in device["actions"]
                    ]}
                    for device in body["devices"]
                ],
            })
        if self.path == "/v1.0/groups/group-1/actions":
            return self._send(200, {
                "status": "ok",
                "request_id": "r-group",
                "devices": [{"id": "lamp-id-1", "capabilities": [
                    {"type": body["actions"][0]["type"],
                     "state": {"instance": body["actions"][0]["state"]["instance"],
                               "action_result": {"status": "ERROR",
                                                 "error_code": "DEVICE_UNREACHABLE"}}}
                ]}],
            })
        if self.path == "/v1.0/scenarios/sc-1/actions":
            return self._send(200, {"status": "ok", "request_id": "r-scenario"})
        return self._send(404, {"status": "error", "message": "Сценарий не найден"})


class CliTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), Handler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        Handler.received.clear()
        self.base = f"http://127.0.0.1:{self.port}"

    def run_cli(self, *argv):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = cli.main(["--token", "test-token", "--base-url", self.base, *argv])
        return code, buffer.getvalue()

    def test_info_lists_devices_and_scenarios(self):
        code, output = self.run_cli("info")
        self.assertEqual(code, 0)
        self.assertIn("Лампа", output)
        self.assertIn("Уходим", output)
        self.assertIn("(неактивен)", output)

    def test_devices_online_filter(self):
        _, output = self.run_cli("devices", "--online")
        self.assertIn("Лампа", output)
        self.assertNotIn("Датчик температуры", output)

    def test_resolve_by_alias(self):
        _, output = self.run_cli("device", "свет в гостиной")
        self.assertIn("Лампа", output)

    def test_on_builds_on_off_action(self):
        code, output = self.run_cli("on", "Лампа")
        self.assertEqual(code, 0)
        self.assertIn("DONE", output)
        path, body = Handler.received[-1]
        self.assertEqual(path, "/v1.0/devices/actions")
        self.assertEqual(body["devices"][0]["actions"][0],
                         {"type": "devices.capabilities.on_off",
                          "state": {"instance": "on", "value": True}})

    def test_relative_range_action(self):
        self.run_cli("set", "Лампа", "volume=-10")
        _, body = Handler.received[-1]
        self.assertEqual(body["devices"][0]["actions"][0]["state"],
                         {"instance": "volume", "relative": True, "value": -10})

    def test_rgb_hex_action(self):
        self.run_cli("set", "Лампа", "rgb=#ff8800")
        _, body = Handler.received[-1]
        self.assertEqual(body["devices"][0]["actions"][0]["state"]["value"], 0xFF8800)

    def test_group_reports_per_device_error(self):
        code, output = self.run_cli("group", "Свет гостиная", "off")
        self.assertEqual(code, 0)
        self.assertIn("ERROR", output)
        self.assertIn("DEVICE_UNREACHABLE", output)

    def test_inactive_scenario_is_rejected(self):
        with self.assertRaises(SystemExit) as ctx:
            self.run_cli("scenario", "Старый")
        self.assertEqual(ctx.exception.code, 2)
        self.assertEqual(Handler.received, [])

    def test_bad_token_exits_nonzero(self):
        buffer = io.StringIO()
        with self.assertRaises(SystemExit) as ctx, redirect_stdout(buffer):
            cli.main(["--token", "wrong", "--base-url", self.base, "info"])
        self.assertEqual(ctx.exception.code, 1)


if __name__ == "__main__":
    unittest.main()
