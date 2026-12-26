#!/usr/bin/env python3
"""CLI for the Yandex Smart Home user API (api.iot.yandex.net).

Requires an OAuth token with the iot:view and iot:control scopes.
Only the standard library is used, so no dependencies are needed.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_BASE_URL = "https://api.iot.yandex.net"
TOKEN_ENV = "YANDEX_IOT_TOKEN"
BASE_ENV = "YANDEX_IOT_BASE"
TOKEN_FILES = (".yandex_token", os.path.join("~", ".yandex_token"))

CAPABILITY_BY_INSTANCE = {
    "on": "devices.capabilities.on_off",
    "brightness": "devices.capabilities.range",
    "temperature": "devices.capabilities.range",
    "volume": "devices.capabilities.range",
    "channel": "devices.capabilities.range",
    "humidity": "devices.capabilities.range",
    "open": "devices.capabilities.range",
    "hsv": "devices.capabilities.color_setting",
    "rgb": "devices.capabilities.color_setting",
    "temperature_k": "devices.capabilities.color_setting",
    "scene": "devices.capabilities.color_setting",
    "mute": "devices.capabilities.toggle",
    "pause": "devices.capabilities.toggle",
    "backlight": "devices.capabilities.toggle",
    "oscillation": "devices.capabilities.toggle",
    "keep_warm": "devices.capabilities.toggle",
    "controls_locked": "devices.capabilities.toggle",
    "ionization": "devices.capabilities.toggle",
    "thermostat": "devices.capabilities.mode",
    "fan_speed": "devices.capabilities.mode",
    "swing": "devices.capabilities.mode",
    "program": "devices.capabilities.mode",
    "input_source": "devices.capabilities.mode",
    "work_speed": "devices.capabilities.mode",
    "cleanup_mode": "devices.capabilities.mode",
    "tea_mode": "devices.capabilities.mode",
    "coffee_mode": "devices.capabilities.mode",
    "dishwashing": "devices.capabilities.mode",
    "ventilation_mode": "devices.capabilities.mode",
    "heat": "devices.capabilities.mode",
}

BOOL_INSTANCES = {"on", "mute", "pause", "backlight", "oscillation", "keep_warm",
                  "controls_locked", "ionization"}

COLOR_SCENES = ("alarm", "alice", "candle", "dinner", "fantasy", "garland", "jungle",
                "movie", "neon", "night", "ocean", "party", "reading", "rest",
                "romance", "siren")


class ApiError(Exception):
    def __init__(self, message: str, status: int | None = None, request_id: str | None = None):
        super().__init__(message)
        self.status = status
        self.request_id = request_id


def die(message: str, code: int = 2) -> "NoReturn":
    print(f"Ошибка: {message}", file=sys.stderr)
    raise SystemExit(code)


def read_token(explicit: str | None) -> str:
    if explicit:
        return explicit.strip()
    from_env = os.environ.get(TOKEN_ENV)
    if from_env:
        return from_env.strip()
    for candidate in TOKEN_FILES:
        path = os.path.expanduser(candidate)
        if os.path.isfile(path):
            with open(path, "r", encoding="utf-8") as handle:
                token = handle.read().strip()
            if token:
                return token
    die(
        "не найден OAuth-токен. Передайте --token, задайте переменную окружения "
        f"{TOKEN_ENV} или положите токен в файл .yandex_token в текущей папке."
    )


class Client:
    def __init__(self, token: str, base_url: str = DEFAULT_BASE_URL, timeout: float = 30.0):
        self.token = token
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def request(self, method: str, path: str, body: dict | None = None) -> dict:
        url = f"{self.base_url}{path}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = urllib.request.Request(url, data=data, method=method)
        request.add_header("Authorization", f"Bearer {self.token}")
        request.add_header("Accept", "application/json")
        if data is not None:
            request.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read().decode("utf-8")
        except urllib.error.HTTPError as error:
            raw = error.read().decode("utf-8", errors="replace")
            payload = {}
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError:
                pass
            message = payload.get("message") or raw or error.reason
            hint = {
                401: "токен недействителен или отозван — выпустите новый",
                403: "у токена нет нужного скоупа (iot:view / iot:control)",
                404: "объект не найден в вашем умном доме",
                429: "слишком много запросов — подождите немного",
            }.get(error.code)
            if hint:
                message = f"{message} ({hint})"
            raise ApiError(str(message), error.code, payload.get("request_id"))
        except urllib.error.URLError as error:
            raise ApiError(f"сеть недоступна: {error.reason}")
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            raise ApiError(f"неожиданный ответ сервера: {raw[:200]}")

    def user_info(self) -> dict:
        return self.request("GET", "/v1.0/user/info")

    def device(self, device_id: str) -> dict:
        return self.request("GET", f"/v1.0/devices/{urllib.parse.quote(device_id)}")

    def device_actions(self, devices: list[dict]) -> dict:
        return self.request("POST", "/v1.0/devices/actions", {"devices": devices})

    def group_actions(self, group_id: str, actions: list[dict]) -> dict:
        return self.request(
            "POST",
            f"/v1.0/groups/{urllib.parse.quote(group_id)}/actions",
            {"actions": actions},
        )

    def run_scenario(self, scenario_id: str) -> dict:
        return self.request(
            "POST", f"/v1.0/scenarios/{urllib.parse.quote(scenario_id)}/actions"
        )


def find_entity(items: list[dict], query: str) -> dict | None:
    lowered = query.strip().lower()
    for item in items:
        if str(item.get("id", "")).lower() == lowered:
            return item
    for item in items:
        names = [item.get("name") or ""] + list(item.get("aliases") or [])
        if any(name.lower() == lowered for name in names):
            return item
    matches = [
        item
        for item in items
        if any(lowered in (name or "").lower() for name in [item.get("name") or ""] + list(item.get("aliases") or []))
    ]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        names = ", ".join(sorted({item.get("name", "?") for item in matches}))
        raise ApiError(f"под «{query}» подходит несколько объектов: {names}")
    return None


def resolve_scenario(client: Client, query: str) -> dict:
    info = client.user_info()
    scenario = find_entity(info.get("scenarios") or [], query)
    if not scenario:
        raise ApiError(f"сценарий «{query}» не найден. Список: yandex_smart_home.py scenarios")
    return scenario


def resolve_group(client: Client, query: str) -> dict:
    info = client.user_info()
    group = find_entity(info.get("groups") or [], query)
    if not group:
        raise ApiError(f"группа «{query}» не найдена")
    return group


def coerce_bool(value: str) -> bool:
    normalized = value.strip().lower()
    if normalized in {"1", "true", "on", "yes", "да", "вкл", "включить"}:
        return True
    if normalized in {"0", "false", "off", "no", "нет", "выкл", "выключить"}:
        return False
    raise ApiError(f"ожидалось true/false, получено «{value}»")


def coerce_number(value: str) -> float | int:
    try:
        number = float(value)
    except ValueError:
        raise ApiError(f"ожидалось число, получено «{value}»")
    return int(number) if number.is_integer() else number


def coerce_hsv(value: str) -> dict:
    parts = value.strip().split(",")
    if len(parts) != 3:
        raise ApiError(f"ожидался цвет вида hsv=255,100,50, получено «{value}»")
    try:
        hue, saturation, brightness = (int(part) for part in parts)
    except ValueError:
        raise ApiError(f"ожидался цвет вида hsv=255,100,50, получено «{value}»")
    if not (0 <= hue <= 360 and 0 <= saturation <= 100 and 0 <= brightness <= 100):
        raise ApiError(f"HSV вне диапазона (h 0-360, s/v 0-100): «{value}»")
    return {"h": hue, "s": saturation, "v": brightness}


def coerce_rgb(value: str) -> int:
    text = value.strip().lstrip("#")
    if "," in text:
        parts = [int(part) for part in text.split(",")]
        if len(parts) != 3 or any(part < 0 or part > 255 for part in parts):
            raise ApiError(f"ожидался цвет вида 255,0,0 или #ff0000, получено «{value}»")
        red, green, blue = parts
        return (red << 16) + (green << 8) + blue
    try:
        number = int(text, 16)
    except ValueError:
        raise ApiError(f"ожидался цвет вида #ff0000, получено «{value}»")
    if not 0 <= number <= 0xFFFFFF:
        raise ApiError(f"цвет вне диапазона 24 бит: «{value}»")
    return number


def build_action(instance: str, raw_value: str) -> dict:
    capability = CAPABILITY_BY_INSTANCE.get(instance)
    if not capability:
        raise ApiError(
            f"неизвестная функция «{instance}». Известные: "
            + ", ".join(sorted(CAPABILITY_BY_INSTANCE))
        )
    if instance in BOOL_INSTANCES:
        state = {"instance": instance, "value": coerce_bool(raw_value)}
    elif capability.endswith("mode"):
        state = {"instance": instance, "value": raw_value.strip().lower()}
    elif capability.endswith("range"):
        relative = raw_value.strip().startswith(("+", "-"))
        state = {
            "instance": instance,
            "relative": relative,
            "value": coerce_number(raw_value),
        }
    elif instance == "rgb":
        state = {"instance": instance, "value": coerce_rgb(raw_value)}
    elif instance == "hsv":
        state = {"instance": instance, "value": coerce_hsv(raw_value)}
    elif instance == "scene":
        scene = raw_value.strip().lower()
        if scene not in COLOR_SCENES:
            raise ApiError(
                f"неизвестная световая сцена «{scene}». Допустимые: "
                + ", ".join(COLOR_SCENES)
            )
        state = {"instance": instance, "value": scene}
    else:
        state = {"instance": instance, "value": coerce_number(raw_value)}
    return {"type": capability, "state": state}


def build_actions(tokens: list[str]) -> list[dict]:
    if not tokens:
        raise ApiError("не указано ни одного действия")
    actions = []
    for token in tokens:
        if token.lower() in {"on", "вкл", "включить"}:
            actions.append({"type": "devices.capabilities.on_off",
                            "state": {"instance": "on", "value": True}})
        elif token.lower() in {"off", "выкл", "выключить"}:
            actions.append({"type": "devices.capabilities.on_off",
                            "state": {"instance": "on", "value": False}})
        elif "=" in token:
            instance, _, value = token.partition("=")
            actions.append(build_action(instance.strip(), value))
        else:
            raise ApiError(f"не понял действие «{token}». Формат: on, off или brightness=40")
    return actions


def format_state(capability: dict) -> str:
    state = capability.get("state") or {}
    instance = state.get("instance")
    if instance is None:
        return ""
    value = state.get("value")
    if isinstance(value, dict):
        value = "/".join(str(value.get(key)) for key in ("h", "s", "v"))
    elif isinstance(value, float) and value.is_integer():
        value = int(value)
    return f"{instance}={value}"


def describe_device(device: dict) -> str:
    parts = []
    for capability in device.get("capabilities") or []:
        rendered = format_state(capability)
        if rendered:
            parts.append(rendered)
    for prop in device.get("properties") or []:
        rendered = format_state(prop)
        if rendered:
            parts.append(rendered)
    return " ".join(parts)


def describe_state(state: str | None) -> str:
    return {"online": "online", "offline": "offline"}.get(state or "", state or "")


def room_names(info: dict) -> dict:
    return {room.get("id"): room.get("name") for room in info.get("rooms") or []}


def print_result(result: dict, names: dict | None = None) -> None:
    request_id = result.get("request_id")
    devices = result.get("devices") or []
    if not devices:
        print(f"Готово (request_id={request_id})")
        return
    names = names or {}
    for device in devices:
        label = names.get(device.get("id")) or device.get("id")
        for capability in device.get("capabilities") or []:
            state = capability.get("state") or {}
            outcome = state.get("action_result") or {}
            status = outcome.get("status", "?")
            details = state.get("instance", "?")
            if status != "DONE":
                details += f" {outcome.get('error_code', '')}".rstrip()
            print(f"{label}: {capability.get('type')} {details} -> {status}")
    print(f"request_id={request_id}")


def emit(payload, as_json: bool, renderer) -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        renderer(payload)


def cmd_info(client: Client, args) -> None:
    info = client.user_info()
    rooms = room_names(info)

    def render(data: dict) -> None:
        households = data.get("households") or []
        for household in households:
            print(f"Дом: {household.get('name')}")
        print(f"Комнат: {len(data.get('rooms') or [])}, устройств: {len(data.get('devices') or [])}, "
              f"сценариев: {len(data.get('scenarios') or [])}")
        print("\nУстройства:")
        for device in data.get("devices") or []:
            room = rooms.get(device.get("room")) or "—"
            print(f"  {room} / {device.get('name')}  ({device.get('type')})  id={device.get('id')}")
            detail = describe_device(device)
            if detail:
                print(f"      {detail}")
        print("\nСценарии:")
        for scenario in data.get("scenarios") or []:
            flag = "активен" if scenario.get("is_active") else "неактивен"
            print(f"  {scenario.get('name')}  id={scenario.get('id')}  ({flag})")

    emit(info, args.json, render)


def cmd_devices(client: Client, args) -> None:
    info = client.user_info()
    rooms = room_names(info)
    devices = info.get("devices") or []
    if args.room:
        room_ids = {room_id for room_id, name in rooms.items()
                    if args.room.lower() in (name or "").lower()}
        devices = [device for device in devices if device.get("room") in room_ids]
    if args.online:
        devices = [device for device in online_devices(client, devices) if device.get("state") == "online"]

    def render(items: list[dict]) -> None:
        for device in items:
            room = rooms.get(device.get("room")) or "—"
            prefix = f"{describe_state(device.get('state')):7} " if args.online else ""
            print(f"{prefix}{room:15} {device.get('name'):25} {device.get('id')}")

    emit(devices, args.json, render)


def online_devices(client: Client, devices: list[dict]) -> list[dict]:
    """user/info has no online flag, so ask each device for its own state."""
    from concurrent.futures import ThreadPoolExecutor

    def fetch(device: dict) -> dict:
        try:
            state = client.device(device["id"]).get("state")
        except ApiError:
            state = None
        return {**device, "state": state}

    if not devices:
        return []
    with ThreadPoolExecutor(max_workers=min(8, len(devices))) as pool:
        return list(pool.map(fetch, devices))


def cmd_device(client: Client, args) -> None:
    info = client.user_info()
    target = find_entity(info.get("devices") or [], args.query)
    if not target:
        raise ApiError(f"устройство «{args.query}» не найдено. Список: yandex_smart_home.py devices")
    device = client.device(target["id"])
    room = room_names(info).get(device.get("room"))

    def render(data: dict) -> None:
        print(f"{data.get('name')} ({data.get('type')}) — {describe_state(data.get('state'))}")
        print(f"id: {data.get('id')}  комната: {room or '—'}")
        print("\nУмения:")
        for capability in data.get("capabilities") or []:
            rendered = format_state(capability)
            if rendered:
                print(f"  {capability.get('type')}: {rendered}")
        print("\nСвойства:")
        for prop in data.get("properties") or []:
            rendered = format_state(prop)
            if rendered:
                print(f"  {prop.get('type')}: {rendered}")

    emit(device, args.json, render)


def cmd_actions(client: Client, args) -> None:
    info = client.user_info()
    device = find_entity(info.get("devices") or [], args.query)
    if not device:
        raise ApiError(f"устройство «{args.query}» не найдено. Список: yandex_smart_home.py devices")
    actions = build_actions(args.actions)
    result = client.device_actions([{"id": device["id"], "actions": actions}])
    emit(result, args.json, lambda data: print_result(data, {device["id"]: device.get("name")}))


def cmd_group(client: Client, args) -> None:
    group = resolve_group(client, args.query)
    actions = build_actions(args.actions)
    result = client.group_actions(group["id"], actions)
    info = client.user_info()
    names = {device.get("id"): device.get("name") for device in info.get("devices") or []}
    emit(result, args.json, lambda data: print_result(data, names))


def cmd_scenario(client: Client, args) -> None:
    scenario = resolve_scenario(client, args.query)
    if not scenario.get("is_active", True):
        die(f"сценарий «{scenario.get('name')}» неактивен и не может быть запущен")
    result = client.run_scenario(scenario["id"])
    emit(result, args.json, lambda data: print(
        f"Сценарий «{scenario.get('name')}» запущен (request_id={data.get('request_id')})"))


def cmd_scenarios(client: Client, args) -> None:
    scenarios = client.user_info().get("scenarios") or []

    def render(items: list[dict]) -> None:
        for scenario in items:
            flag = "активен" if scenario.get("is_active") else "неактивен"
            print(f"{scenario.get('name'):30} {scenario.get('id')}  ({flag})")

    emit(scenarios, args.json, render)


def cmd_raw(client: Client, args) -> None:
    body = json.loads(args.data) if args.data else None
    result = client.request(args.method.upper(), args.path, body)
    emit(result, True, print)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="yandex_smart_home.py",
        description="Управление Яндекс Умным домом через api.iot.yandex.net",
    )
    parser.add_argument("--token", help=f"OAuth-токен (иначе ${TOKEN_ENV} или .yandex_token)")
    parser.add_argument("--base-url", default=os.environ.get(BASE_ENV, DEFAULT_BASE_URL),
                        help=argparse.SUPPRESS)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", default=argparse.SUPPRESS,
                        help="выводить сырой JSON")
    parser.add_argument("--json", action="store_true", help="выводить сырой JSON")
    subparsers = parser.add_subparsers(dest="command", required=True)

    info = subparsers.add_parser("info", help="полный снимок дома", parents=[common])
    info.set_defaults(func=cmd_info)

    devices = subparsers.add_parser("devices", help="список устройств", parents=[common])
    devices.add_argument("--room", help="фильтр по названию комнаты")
    devices.add_argument("--online", action="store_true", help="только онлайн-устройства")
    devices.set_defaults(func=cmd_devices)

    device = subparsers.add_parser("device", help="состояние устройства", parents=[common])
    device.add_argument("query", help="id, имя или часть имени")
    device.set_defaults(func=cmd_device)

    on = subparsers.add_parser("on", help="включить устройство", parents=[common])
    on.add_argument("query")
    on.set_defaults(func=cmd_actions, actions=["on"])

    off = subparsers.add_parser("off", help="выключить устройство", parents=[common])
    off.add_argument("query")
    off.set_defaults(func=cmd_actions, actions=["off"])

    setter = subparsers.add_parser(
        "set", help="задать функции: brightness=40 volume=-10 temperature=23 scene=candle rgb=#ff0000",
        parents=[common])
    setter.add_argument("query")
    setter.add_argument("actions", nargs="+")
    setter.set_defaults(func=cmd_actions)

    scenario = subparsers.add_parser("scenario", help="запустить сценарий", parents=[common])
    scenario.add_argument("query")
    scenario.set_defaults(func=cmd_scenario)

    scenarios = subparsers.add_parser("scenarios", help="список сценариев", parents=[common])
    scenarios.set_defaults(func=cmd_scenarios)

    group = subparsers.add_parser("group", help="действия на группу устройств", parents=[common])
    group.add_argument("query")
    group.add_argument("actions", nargs="+")
    group.set_defaults(func=cmd_group)

    raw = subparsers.add_parser("raw", help="произвольный запрос к API", parents=[common])
    raw.add_argument("method")
    raw.add_argument("path")
    raw.add_argument("--data", help="JSON-тело запроса")
    raw.set_defaults(func=cmd_raw)

    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    args = build_parser().parse_args(argv)
    client = Client(read_token(args.token), args.base_url)
    try:
        args.func(client, args)
    except ApiError as error:
        suffix = f" [request_id={error.request_id}]" if error.request_id else ""
        die(f"{error}{suffix}", 1)
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
