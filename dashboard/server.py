"""Local web dashboard for the Yandex Smart Home user API.

Runs a stdlib HTTP server on port 3333, keeps the OAuth token server-side and
serves a single-page UI for controlling devices plus a command line.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import yandex_smart_home as api  # noqa: E402
from commands import parse_command  # noqa: E402
import rules  # noqa: E402

STATIC_DIR = Path(__file__).resolve().parent / "static"
DEFAULT_PORT = 3333
ONLINE_TTL = 60.0

ONLINE_CACHE: dict[str, tuple[float, str]] = {}
ENGINE: "rules.Engine | None" = None
ACCESS_KEY = os.environ.get("DASHBOARD_KEY", "").strip()


def build_state(client: api.Client) -> dict:
    info = client.user_info()
    devices = info.get("devices") or []
    rooms = {room.get("id"): room.get("name") for room in info.get("rooms") or []}

    def fetch(device: dict) -> dict:
        device_id = device["id"]
        cached = ONLINE_CACHE.get(device_id)
        now = time.time()
        if cached and now - cached[0] < ONLINE_TTL:
            status = cached[1]
        else:
            try:
                status = client.device(device_id).get("state") or "unknown"
            except api.ApiError:
                status = "unknown"
            ONLINE_CACHE[device_id] = (now, status)
        return {
            "id": device_id,
            "name": device.get("name"),
            "type": device.get("type"),
            "room_id": device.get("room"),
            "room": rooms.get(device.get("room")) or "Без комнаты",
            "online": status,
            "capabilities": device.get("capabilities") or [],
            "properties": device.get("properties") or [],
        }

    with ThreadPoolExecutor(max_workers=min(8, max(1, len(devices)))) as pool:
        enriched = list(pool.map(fetch, devices))

    households = [household.get("name") for household in info.get("households") or []]
    return {
        "household": households[0] if households else "Мой дом",
        "rooms": [{"id": room_id, "name": name} for room_id, name in rooms.items()],
        "devices": enriched,
        "scenarios": info.get("scenarios") or [],
        "groups": info.get("groups") or [],
        "fetched_at": time.time(),
    }


def _action_object(action: dict) -> dict:
    instance = action["instance"]
    capability = api.CAPABILITY_BY_INSTANCE.get(instance)
    if not capability:
        raise api.ApiError(f"неизвестная функция «{instance}»")
    state = {"instance": instance}
    if action.get("relative"):
        state["relative"] = True
    state["value"] = normalize_value(instance, action["value"])
    return {"type": capability, "state": state}


def curl_for(method: str, path: str, body: dict | None = None,
             token_placeholder: str = "$YANDEX_IOT_TOKEN") -> str:
    """Build a copy-pasteable curl command for the same API call."""
    lines = [f"curl -X {method} 'https://api.iot.yandex.net{path}'",
             f"  -H 'Authorization: Bearer {token_placeholder}'"]
    if body is not None:
        pretty = json.dumps(body, ensure_ascii=False, indent=2).replace("'", "'\\''")
        lines.append("  -H 'Content-Type: application/json'")
        lines.append(f"  -d '{pretty}'")
    return " \\\n".join(lines)


def normalize_value(instance: str, value):
    """The API wants rgb as a 24-bit integer and hsv as an {h,s,v} object."""
    if instance == "rgb":
        if isinstance(value, int):
            return value
        text = str(value).strip().lstrip("#")
        if "," in text:
            red, green, blue = (int(part) for part in text.split(","))
            return (red << 16) + (green << 8) + blue
        return int(text, 16)
    if instance == "hsv":
        if isinstance(value, dict):
            return value
        hue, saturation, brightness = (int(part) for part in str(value).split(","))
        return {"h": hue, "s": saturation, "v": brightness}
    return value


class Handler(BaseHTTPRequestHandler):
    client: api.Client
    server_version = "YandexHomeDashboard/1.0"

    def log_message(self, fmt, *args):  # keep the console quiet but useful
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _send(self, code: int, payload, content_type: str = "application/json") -> None:
        if isinstance(payload, (dict, list)):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        else:
            body = payload.encode("utf-8") if isinstance(payload, str) else payload
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json_body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if not length:
            return {}
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except json.JSONDecodeError:
            raise api.ApiError("тело запроса не JSON")

    def do_HEAD(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        target = (STATIC_DIR / ("index.html" if parsed.path in {"", "/", "/index.html"}
                                else parsed.path.lstrip("/"))).resolve()
        if STATIC_DIR not in target.parents and target != STATIC_DIR or not target.is_file():
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _auth(self, body: dict) -> None:
        supplied = str(body.get("key") or "")
        if ACCESS_KEY and supplied != ACCESS_KEY:
            return self._send(403, {"error": "неверный ключ"})
        payload = b"ok"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header(
            "Set-Cookie",
            f"dash_key={urllib.parse.quote(supplied)}; Path=/; "
            "HttpOnly; Secure; SameSite=Lax; Max-Age=31536000")
        self.end_headers()
        self.wfile.write(payload)

    def _authorized(self) -> bool:
        """Require the access key for API calls when one is configured."""
        if not ACCESS_KEY:
            return True
        parsed = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(parsed.query)
        supplied = (self.headers.get("X-Access-Key")
                    or (query.get("key") or [""])[0]
                    or self._cookie_key())
        if supplied == ACCESS_KEY:
            return True
        self._send(401, {"error": "нужен ключ доступа", "auth": True})
        return False

    def _cookie_key(self) -> str:
        raw = self.headers.get("Cookie") or ""
        for part in raw.split(";"):
            name, _, value = part.strip().partition("=")
            if name == "dash_key":
                return urllib.parse.unquote(value)
        return ""

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            if path == "/api/health":
                return self._send(200, {"ok": True, "auth": bool(ACCESS_KEY)})
            if path == "/api/auth":
                return self._auth(self._json_body())
            if path in {"/", "/index.html"}:
                return self._static("index.html", "text/html; charset=utf-8")
            if path.startswith("/static/"):
                return self._static(path[len("/static/"):])
            if not self._authorized():
                return None
            if path == "/api/state":
                return self._send(200, build_state(self.client))
            if path == "/api/rules":
                return self._send(200, self._rules_payload())
            if path == "/favicon.ico":
                return self._send(204, b"", "image/x-icon")
            return self._send(404, {"error": "not found"})
        except api.ApiError as error:
            return self._send(self._error_code(error), self._error_body(error))

    def _error_code(self, error: "api.ApiError") -> int:
        # Cloudflare (and most proxies) replace origin 5xx pages with their own,
        # which hides the real message, so client-side API errors stay 4xx.
        if error.status and 400 <= error.status < 500:
            return error.status
        if error.status is None:
            return 400
        return 502

    def _error_body(self, error: "api.ApiError") -> dict:
        body = {"error": str(error)}
        if error.status:
            body["api_status"] = error.status
        if error.request_id:
            body["request_id"] = error.request_id
        return body

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            body = self._json_body()
            if path == "/api/auth":
                return self._auth(body)
            if not self._authorized():
                return None
            if path == "/api/device":
                return self._device(body)
            if path == "/api/group":
                return self._group(body)
            if path == "/api/scenario":
                return self._scenario(body)
            if path == "/api/command":
                return self._command(body)
            if path == "/api/rules":
                return self._save_rule(body)
            if path == "/api/rules/delete":
                return self._delete_rule(body)
            if path == "/api/rules/test":
                return self._test_rule(body)
            if path == "/api/rules/run":
                return self._run_rule(body)
            return self._send(404, {"error": "not found"})
        except api.ApiError as error:
            return self._send(self._error_code(error), self._error_body(error))

    def _rules_payload(self) -> dict:
        with rules.LOCK:
            stored = rules.load_rules()
        state = build_state(self.client)
        output = []
        for rule in stored:
            verdict = rules.evaluate(rule, state)
            cooldown = rules.cooldown_left(rule)
            output.append({
                **rule,
                "evaluation": verdict,
                "cooldown_left": cooldown,
                "action_curl": curl_for("POST", "/v1.0/devices/actions",
                                        {"devices": rules.build_action_objects(rule)})
                if rule.get("actions") else "",
            })
        return {"rules": output, "engine": {"interval": ENGINE.interval,
                                            "last_run": ENGINE.last_run}}

    def _save_rule(self, body: dict) -> None:
        rule_id = body.get("id")
        with rules.LOCK:
            stored = rules.load_rules()
            existing = next((rule for rule in stored if rule["id"] == rule_id), None)
            rule = rules.normalize_rule(body, existing)
            if existing is None:
                stored.append(rule)
            else:
                stored = [rule if item["id"] == rule_id else item for item in stored]
            rules.save_rules(stored)
        return self._send(200, {"rule": rule, "rules": self._rules_payload()["rules"]})

    def _delete_rule(self, body: dict) -> None:
        rule_id = body.get("id")
        if not rule_id:
            raise api.ApiError("нужен id правила")
        with rules.LOCK:
            stored = [rule for rule in rules.load_rules() if rule["id"] != rule_id]
            rules.save_rules(stored)
        return self._send(200, {"rules": self._rules_payload()["rules"]})

    def _test_rule(self, body: dict) -> None:
        state = build_state(self.client)
        rule = rules.normalize_rule(body, None)
        verdict = rules.evaluate(rule, state)
        preview = {"devices": rules.build_action_objects(rule)} if rule.get("actions") else {}
        return self._send(200, {
            "evaluation": verdict,
            "actions": len(rule.get("actions") or []),
            "curl": curl_for("POST", "/v1.0/devices/actions", preview) if preview else "",
        })

    def _run_rule(self, body: dict) -> None:
        rule_id = body.get("id")
        with rules.LOCK:
            stored = rules.load_rules()
            rule = next((item for item in stored if item["id"] == rule_id), None)
        if not rule:
            raise api.ApiError("правило не найдено")
        if not rule.get("actions"):
            raise api.ApiError("у правила нет действий")
        payload = rules.build_action_objects(rule)
        result = self.client.device_actions(payload)
        for action in rule["actions"]:
            ONLINE_CACHE.pop(action["device_id"], None)
        with rules.LOCK:
            stored = rules.load_rules()
            for item in stored:
                if item["id"] == rule_id:
                    item["last_fired"] = time.time()
                    item["last_result"] = "manual"
            rules.save_rules(stored)
        return self._send(200, {"result": result,
                                "curl": curl_for("POST", "/v1.0/devices/actions",
                                                 {"devices": payload})})

    def _static(self, name: str, content_type: str | None = None) -> None:
        target = (STATIC_DIR / name).resolve()
        if STATIC_DIR not in target.parents and target != STATIC_DIR:
            return self._send(403, {"error": "forbidden"})
        if not target.is_file():
            return self._send(404, {"error": "not found"})
        types = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                 ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml"}
        return self._send(200, target.read_bytes(),
                          content_type or types.get(target.suffix, "application/octet-stream"))

    def _device(self, body: dict) -> None:
        device_id = body.get("id")
        actions = body.get("actions") or []
        if not device_id or not actions:
            raise api.ApiError("нужны id устройства и список действий")
        payload = [{"id": device_id, "actions": [_action_object(a) for a in actions]}]
        result = self.client.device_actions(payload)
        ONLINE_CACHE.pop(device_id, None)
        return self._send(200, {"result": result,
                                "curl": curl_for("POST", "/v1.0/devices/actions",
                                                 {"devices": payload})})

    def _group(self, body: dict) -> None:
        group_id = body.get("id")
        actions = body.get("actions") or []
        if not group_id or not actions:
            raise api.ApiError("нужны id группы и список действий")
        action_objects = [_action_object(a) for a in actions]
        result = self.client.group_actions(group_id, action_objects)
        ONLINE_CACHE.clear()
        return self._send(200, {"result": result,
                                "curl": curl_for("POST",
                                                 f"/v1.0/groups/{group_id}/actions",
                                                 {"actions": action_objects})})

    def _scenario(self, body: dict) -> None:
        scenario_id = body.get("id")
        if not scenario_id:
            raise api.ApiError("нужен id сценария")
        return self._send(200, {
            "result": self.client.run_scenario(scenario_id),
            "curl": curl_for("POST", f"/v1.0/scenarios/{scenario_id}/actions"),
        })

    def _command(self, body: dict) -> None:
        text = (body.get("text") or "").strip()
        if not text:
            raise api.ApiError("пустая команда")
        state = build_state(self.client)
        plan = parse_command(text, state)
        if plan.kind == "help":
            return self._send(200, {"kind": "help", "message": plan.message,
                                    "lines": plan.message.split("\n")})
        if plan.kind == "refresh":
            ONLINE_CACHE.clear()
            return self._send(200, {"kind": "refresh", "message": "Состояние обновлено"})
        if plan.kind == "error":
            return self._send(200, {"kind": "error", "message": plan.message})
        if plan.kind == "scenario":
            scenario = plan.scenario or {}
            if not scenario.get("is_active", True):
                return self._send(200, {"kind": "error",
                                        "message": f"Сценарий «{scenario.get('name')}» неактивен"})
            result = self.client.run_scenario(scenario["id"])
            return self._send(200, {
                "kind": "scenario", "message": plan.message, "result": result,
                "curl": curl_for("POST", f"/v1.0/scenarios/{scenario['id']}/actions"),
            })
        payload = [{"id": device["id"],
                    "actions": [_action_object(a) for a in plan.actions]}
                   for device in plan.targets]
        result = self.client.device_actions(payload)
        for device in plan.targets:
            ONLINE_CACHE.pop(device["id"], None)
        return self._send(200, {"kind": "action", "message": plan.message, "result": result,
                                "curl": curl_for("POST", "/v1.0/devices/actions",
                                                 {"devices": payload})})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Дашборд Яндекс Умного дома")
    parser.add_argument("--port", type=int, default=int(os.environ.get("DASHBOARD_PORT", DEFAULT_PORT)))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--token", help="OAuth-токен (иначе YANDEX_IOT_TOKEN или .yandex_token)")
    parser.add_argument("--key", help="ключ доступа к дашборду (иначе DASHBOARD_KEY)")
    args = parser.parse_args(argv)

    global ACCESS_KEY
    ACCESS_KEY = (args.key or os.environ.get("DASHBOARD_KEY", "")).strip()

    Handler.client = api.Client(api.read_token(args.token))
    global ENGINE
    ENGINE = rules.Engine(Handler.client)
    ENGINE.start()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Дашборд: http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nОстановлен")
    finally:
        ENGINE.stop()
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
