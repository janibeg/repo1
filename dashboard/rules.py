"""Local automation rules for the dashboard.

The official Yandex API cannot create or edit scenarios (only list and run
them), so the dashboard keeps its own rules: an editable condition plus a list
of actions that are executed through the same API.
"""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

RULES_PATH = Path(__file__).resolve().parent / "rules.json"
DEFAULT_TZ = "Europe/Moscow"
LOCK = threading.Lock()

# Windows ships without the IANA database, so fall back to fixed offsets for the
# zones this dashboard realistically uses.
FALLBACK_OFFSETS = {
    "Europe/Moscow": 3,
    "Europe/Kaliningrad": 2,
    "Europe/Samara": 4,
    "Asia/Yekaterinburg": 5,
    "Asia/Omsk": 6,
    "Asia/Novosibirsk": 7,
    "Asia/Krasnoyarsk": 8,
    "Asia/Irkutsk": 8,
    "Asia/Vladivostok": 10,
    "UTC": 0,
}

OPERATORS = {
    ">": lambda a, b: a > b,
    ">=": lambda a, b: a >= b,
    "<": lambda a, b: a < b,
    "<=": lambda a, b: a <= b,
    "==": lambda a, b: a == b,
    "!=": lambda a, b: a != b,
}

DAY_KEYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def _tz(name: str | None):
    try:
        return ZoneInfo(name or DEFAULT_TZ)
    except (ZoneInfoNotFoundError, ValueError):
        offset = FALLBACK_OFFSETS.get(name or DEFAULT_TZ, FALLBACK_OFFSETS[DEFAULT_TZ])
        return timezone(timedelta(hours=offset), name or DEFAULT_TZ)


def load_rules() -> list[dict]:
    if not RULES_PATH.is_file():
        return []
    try:
        data = json.loads(RULES_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    return data if isinstance(data, list) else []


def save_rules(rules: list[dict]) -> None:
    RULES_PATH.write_text(json.dumps(rules, ensure_ascii=False, indent=2), encoding="utf-8")


def new_rule() -> dict:
    return {
        "id": uuid.uuid4().hex[:12],
        "name": "Новое правило",
        "enabled": False,
        "condition": {"type": "sensor", "device_id": "", "instance": "temperature",
                      "op": ">=", "value": 28},
        "schedule": {"time": "09:00", "days": list(DAY_KEYS), "tz": DEFAULT_TZ},
        "cooldown_minutes": 30,
        "actions": [],
        "last_fired": None,
        "last_result": None,
    }


def normalize_rule(payload: dict, existing: dict | None = None) -> dict:
    rule = dict(existing or new_rule())
    rule["name"] = (payload.get("name") or rule["name"]).strip()[:80]
    rule["enabled"] = bool(payload.get("enabled", rule["enabled"]))

    condition = payload.get("condition") or {}
    merged = dict(rule.get("condition") or {})
    merged.update({key: condition[key] for key in condition if key in
                   {"type", "device_id", "instance", "op", "value", "state_value"}})
    merged["type"] = merged.get("type") if merged.get("type") in {"sensor", "schedule"} else "sensor"
    if merged["type"] == "sensor":
        merged["op"] = merged.get("op") if merged.get("op") in OPERATORS else ">="
        try:
            merged["value"] = float(merged.get("value", 0))
        except (TypeError, ValueError):
            merged["value"] = 0.0
    rule["condition"] = merged

    schedule = payload.get("schedule") or {}
    merged_schedule = dict(rule.get("schedule") or {})
    merged_schedule.update({key: schedule[key] for key in schedule
                            if key in {"time", "days", "tz"}})
    days = [day for day in merged_schedule.get("days") or [] if day in DAY_KEYS]
    merged_schedule["days"] = days or list(DAY_KEYS)
    if not merged_schedule.get("time"):
        merged_schedule["time"] = "09:00"
    merged_schedule["tz"] = merged_schedule.get("tz") or DEFAULT_TZ
    rule["schedule"] = merged_schedule

    try:
        rule["cooldown_minutes"] = max(0, int(payload.get("cooldown_minutes",
                                                         rule["cooldown_minutes"])))
    except (TypeError, ValueError):
        rule["cooldown_minutes"] = 30

    actions = payload.get("actions")
    if isinstance(actions, list):
        cleaned = []
        for action in actions:
            if not isinstance(action, dict):
                continue
            device_id = action.get("device_id")
            instance = action.get("instance")
            if not device_id or not instance:
                continue
            cleaned.append({
                "device_id": device_id,
                "device_name": action.get("device_name") or "",
                "instance": instance,
                "value": action.get("value"),
                "relative": bool(action.get("relative")),
            })
        rule["actions"] = cleaned
    return rule


def _sensor_value(state: dict, device_id: str, instance: str):
    for device in state.get("devices") or []:
        if device.get("id") != device_id:
            continue
        for prop in device.get("properties") or []:
            if (prop.get("parameters") or {}).get("instance") == instance:
                value = (prop.get("state") or {}).get("value")
                return value if isinstance(value, (int, float)) else None
        for cap in device.get("capabilities") or []:
            if (cap.get("parameters") or {}).get("instance") == instance:
                value = (cap.get("state") or {}).get("value")
                if isinstance(value, bool):
                    return 1 if value else 0
                return value if isinstance(value, (int, float)) else None
    return None


def evaluate(rule: dict, state: dict, now: datetime | None = None) -> dict:
    """Return {'matched': bool, 'detail': str} for one rule."""
    condition = rule.get("condition") or {}
    if condition.get("type") == "schedule":
        schedule = rule.get("schedule") or {}
        zone = _tz(schedule.get("tz"))
        current = now or datetime.now(zone)
        if current.tzinfo is None:
            current = current.replace(tzinfo=zone)
        current = current.astimezone(zone)
        days = schedule.get("days") or list(DAY_KEYS)
        day_name = DAY_KEYS[current.weekday()]
        try:
            hours, minutes = (int(part) for part in str(schedule.get("time", "09:00")).split(":"))
        except ValueError:
            hours, minutes = 9, 0
        target = current.replace(hour=hours, minute=minutes, second=0, microsecond=0)
        delta = abs((current - target).total_seconds()) / 60
        matched = day_name in days and delta < 1
        zone_name = getattr(zone, "key", None) or str(schedule.get("tz") or DEFAULT_TZ)
        detail = (f"{schedule.get('time', '09:00')} {zone_name}, дни: "
                  f"{', '.join(days) if len(days) < 7 else 'каждый день'}; "
                  f"сейчас {current.strftime('%H:%M')} ({day_name})")
        return {"matched": matched, "detail": detail}

    device_id = condition.get("device_id")
    instance = condition.get("instance") or "temperature"
    op = condition.get("op") or ">="
    threshold = condition.get("value")
    value = _sensor_value(state, device_id, instance) if device_id else None
    if value is None:
        return {"matched": False,
                "detail": f"{instance}: значение недоступно (устройство offline?)"}
    try:
        threshold = float(threshold)
    except (TypeError, ValueError):
        return {"matched": False, "detail": "не задан порог"}
    matched = bool(OPERATORS.get(op, OPERATORS[">="])(value, threshold))
    return {"matched": matched, "detail": f"{instance} = {value} {op} {threshold} → {matched}"}


def cooldown_left(rule: dict, now_ts: float | None = None) -> float:
    last = rule.get("last_fired")
    if not last:
        return 0.0
    elapsed = (now_ts or time.time()) - float(last)
    remaining = float(rule.get("cooldown_minutes") or 0) * 60 - elapsed
    return max(0.0, remaining)


def should_fire(rule: dict, state: dict, now: datetime | None = None) -> dict:
    if not rule.get("enabled"):
        return {"fire": False, "reason": "правило выключено"}
    if not rule.get("actions"):
        return {"fire": False, "reason": "нет действий"}
    if cooldown_left(rule) > 0:
        minutes = round(cooldown_left(rule) / 60, 1)
        return {"fire": False, "reason": f"пауза после срабатывания: ещё {minutes} мин"}
    verdict = evaluate(rule, state, now)
    if not verdict["matched"]:
        return {"fire": False, "reason": verdict["detail"]}
    return {"fire": True, "reason": verdict["detail"]}


def build_action_objects(rule: dict) -> list[dict]:
    from server import _action_object

    return [{"id": action["device_id"],
             "actions": [_action_object({"instance": action["instance"],
                                         "value": action.get("value"),
                                         "relative": action.get("relative")})]}
            for action in rule.get("actions") or []]


class Engine:
    """Background loop that evaluates rules and executes their actions."""

    def __init__(self, client, interval: float = 20.0, state_builder=None):
        self.client = client
        self.interval = interval
        self.state_builder = state_builder
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.last_run: float | None = None
        self.last_errors: list[str] = []

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._loop, name="rules-engine", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                self.tick()
            except Exception as error:  # keep the engine alive
                self.last_errors.append(str(error))
                self.last_errors = self.last_errors[-5:]
            self._stop.wait(self.interval)

    def tick(self) -> list[dict]:
        from server import build_state

        with LOCK:
            rules = load_rules()
        if not any(rule.get("enabled") for rule in rules):
            self.last_run = time.time()
            return []
        state = build_state(self.client)
        fired = []
        for rule in rules:
            decision = should_fire(rule, state)
            if not decision["fire"]:
                continue
            try:
                result = self.client.device_actions(build_action_objects(rule))
                statuses = [
                    ((cap.get("state") or {}).get("action_result") or {}).get("status")
                    for device in result.get("devices") or []
                    for cap in device.get("capabilities") or []
                ]
                rule["last_fired"] = time.time()
                rule["last_result"] = "DONE" if all(s == "DONE" for s in statuses) else "ERROR"
            except Exception as error:
                rule["last_result"] = f"ERROR: {error}"
            fired.append(rule)
        if fired:
            with LOCK:
                current = {rule["id"]: rule for rule in load_rules()}
                for rule in fired:
                    if rule["id"] in current:
                        current[rule["id"]]["last_fired"] = rule["last_fired"]
                        current[rule["id"]]["last_result"] = rule["last_result"]
                save_rules(list(current.values()))
        self.last_run = time.time()
        return fired
