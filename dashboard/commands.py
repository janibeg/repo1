"""Command parser for the dashboard's free-text input.

Turns a short Russian (or English) phrase into a plan the server can execute:
"включи свет в спальне", "яркость лента 50", "кондиционер 22",
"запусти Лето", "цвет лампа красный".
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

ON_WORDS = {"включи", "включить", "включите", "вкл", "on", "зажги", "зажгите", "вруби"}
OFF_WORDS = {"выключи", "выключить", "выключите", "выкл", "off", "погаси", "погасите",
             "отключи", "отключить"}
SCENARIO_WORDS = {"запусти", "запустить", "запустите", "сценарий", "сценария", "run",
                  "активируй", "активировать"}
REFRESH_WORDS = {"обнови", "обновить", "refresh", "статус", "состояние"}
HELP_WORDS = {"помощь", "help", "справка", "команды"}
ALL_WORDS = {"всё", "все", "весь", "вся", "all"}
STOP_WORDS = {"в", "во", "на", "у", "к", "ко", "для", "the", "to", "in", "и", "пожалуйста",
              "мне", "на", "мне"}

TYPE_WORDS = {
    "свет": "devices.types.light", "света": "devices.types.light", "свету": "devices.types.light",
    "лампы": "devices.types.light", "лампа": "devices.types.light", "лампу": "devices.types.light",
    "ламп": "devices.types.light", "освещение": "devices.types.light",
    "розетки": "devices.types.socket", "розетка": "devices.types.socket",
    "розетку": "devices.types.socket",
    "кондиционер": "devices.types.thermostat.ac", "кондей": "devices.types.thermostat.ac",
    "выключатели": "devices.types.switch", "выключатель": "devices.types.switch",
    "телевизор": "devices.types.media_device.tv", "телик": "devices.types.media_device.tv",
    "колонки": "devices.types.smart_speaker", "колонка": "devices.types.smart_speaker",
    "станции": "devices.types.smart_speaker", "станция": "devices.types.smart_speaker",
    "датчики": "devices.types.sensor", "датчик": "devices.types.sensor",
}

MAKE_WORDS = {"сделай", "сделайте", "поставь", "поставьте", "установи", "установите",
              "задай", "задайте", "переключи", "переключите", "change", "set"}

INSTANCE_WORDS = {
    "яркость": ("brightness", None),
    "ярче": ("brightness", "up"),
    "светлее": ("brightness", "up"),
    "тусклее": ("brightness", "down"),
    "темнее": ("brightness", "down"),
    "громкость": ("volume", None),
    "громче": ("volume", "up"),
    "тише": ("volume", "down"),
    "температура": ("temperature", None),
    "температуру": ("temperature", None),
    "температуре": ("temperature", None),
    "темп": ("temperature", None),
    "градус": ("temperature", None),
    "градусов": ("temperature", None),
    "кельвин": ("temperature_k", None),
    "кельвинов": ("temperature_k", None),
    "канал": ("channel", None),
    "теплее": ("temperature", "up"),
    "потеплее": ("temperature", "up"),
    "холоднее": ("temperature", "down"),
    "похолоднее": ("temperature", "down"),
    "прохладнее": ("temperature", "down"),
    "влажность": ("humidity", None),
    "шторы": ("open", None),
    "открыть": ("open", None),
    "закрыть": ("open", "close"),
    "скорость": ("fan_speed", None),
    "вентиляция": ("ventilation_mode", None),
    "цвет": ("rgb", None),
    "сцена": ("scene", None),
    "подсветка": ("backlight", None),
    "звук": ("mute", None),
}

MODE_VALUES = {
    "тепло": ("thermostat", "heat"),
    "жарко": ("thermostat", "heat"),
    "нагрев": ("thermostat", "heat"),
    "обогрев": ("thermostat", "heat"),
    "холод": ("thermostat", "cool"),
    "холодно": ("thermostat", "cool"),
    "прохлада": ("thermostat", "cool"),
    "прохладно": ("thermostat", "cool"),
    "охлаждение": ("thermostat", "cool"),
    "осушение": ("thermostat", "dry"),
    "сушка": ("thermostat", "dry"),
    "вентилировать": ("thermostat", "fan_only"),
    "низкий": ("fan_speed", "low"),
    "низкая": ("fan_speed", "low"),
    "средний": ("fan_speed", "medium"),
    "средняя": ("fan_speed", "medium"),
    "высокий": ("fan_speed", "high"),
    "высокая": ("fan_speed", "high"),
    "турбо": ("fan_speed", "high"),
}

COLOR_NAMES = {
    "красный": "#ff0000", "красная": "#ff0000", "красное": "#ff0000",
    "зеленый": "#00ff00", "зеленая": "#00ff00", "синий": "#0000ff", "синяя": "#0000ff",
    "желтый": "#ffff00", "желтая": "#ffff00", "оранжевый": "#ff8000",
    "фиолетовый": "#8000ff", "розовый": "#ff00aa", "голубой": "#00aaff",
    "бирюзовый": "#00ffcc", "белый": "#ffffff", "белая": "#ffffff",
    "теплый": "#ffcc88", "холодный": "#cce6ff",
}

COLOR_TO_KELVIN = {
    "#ffffff": 4500, "#cce6ff": 6500, "#ffcc88": 2700, "#ffd447": 3400,
    "#ff0000": 4500, "#00ff00": 4500, "#0000ff": 4500, "#ffff00": 4500,
    "#ff8000": 2700, "#8000ff": 4500, "#ff00aa": 4500, "#00aaff": 4500,
    "#00ffcc": 4500,
}

SCENE_NAMES = {    "свеча": "candle", "свечи": "candle", "ночь": "night", "ночной": "night",
    "кино": "movie", "вечеринка": "party", "океан": "ocean", "чтение": "reading",
    "отдых": "rest", "романтика": "romance", "сирена": "siren", "алиса": "alice",
    "гирлянда": "garland", "джунгли": "jungle", "неон": "neon", "ужин": "dinner",
    "фантазия": "fantasy", "тревога": "alarm",
}

ENDINGS = ("ами", "ями", "ого", "его", "ому", "ему", "ыми", "ими", "ах", "ях", "ов", "ев",
           "ам", "ям", "ой", "ей", "ую", "юю", "ые", "ие", "ый", "ий", "ое", "ее", "а", "я",
           "о", "е", "у", "ю", "ы", "и", "ь")


@dataclass
class Plan:
    kind: str
    message: str = ""
    targets: list[dict] = field(default_factory=list)
    actions: list[dict] = field(default_factory=list)
    scenario: dict | None = None
    candidates: list[str] = field(default_factory=list)


def stem(word: str) -> str:
    word = word.lower().replace("ё", "е")
    for ending in ENDINGS:
        if len(word) - len(ending) >= 3 and word.endswith(ending):
            return word[: -len(ending)]
    return word


def tokenize(text: str) -> list[str]:
    cleaned = re.sub(r"[^\w\s#+-]", " ", text.lower().replace("ё", "е"))
    return [token for token in cleaned.split() if token]


def device_stems(device: dict) -> list[list[str]]:
    names = [device.get("name") or ""] + list(device.get("aliases") or [])
    return [[stem(word) for word in tokenize(name)] for name in names if name]


def match_devices(query_stems: list[str], devices: list[dict]) -> list[dict]:
    if not query_stems:
        return []
    exact, partial = [], []
    for device in devices:
        for stems in device_stems(device):
            if stems == query_stems:
                exact.append(device)
                break
            if all(any(q == s or s.startswith(q) or q.startswith(s) for s in stems)
                   for q in query_stems):
                partial.append((len(stems), device))
                break
    if exact:
        return exact
    if not partial:
        return []
    best = min(size for size, _ in partial)
    return [device for size, device in partial if size == best]


def match_rooms(query_stems: list[str], rooms: list[dict]) -> list[str]:
    if not query_stems:
        return []
    matched = []
    for room in rooms:
        stems = [stem(word) for word in tokenize(room.get("name") or "")]
        if stems and all(any(q == s or s.startswith(q) or q.startswith(s) for s in stems)
                         for q in query_stems):
            matched.append(room.get("id"))
    return matched


def hex_to_hsv(hex_color: str) -> tuple[int, int, int]:
    import colorsys

    text = hex_color.strip().lstrip("#")
    red, green, blue = (int(text[index:index + 2], 16) / 255 for index in (0, 2, 4))
    hue, saturation, value = colorsys.rgb_to_hsv(red, green, blue)
    return round(hue * 360), round(saturation * 100), round(value * 100)


def has_capability(device: dict, instance: str) -> bool:
    from yandex_smart_home import CAPABILITY_BY_INSTANCE

    wanted = CAPABILITY_BY_INSTANCE.get(instance)
    if not wanted:
        return False
    for capability in device.get("capabilities") or []:
        if capability.get("type") != wanted:
            continue
        params = capability.get("parameters") or {}
        if capability.get("type", "").endswith("color_setting"):
            model = params.get("color_model")
            if instance == "rgb":
                return model == "rgb"
            if instance == "hsv":
                return model == "hsv"
            if instance == "temperature_k":
                return bool(params.get("temperature_k"))
            if instance == "scene":
                return bool(params.get("color_scene"))
            return False
        capability_instance = params.get("instance")
        if capability_instance in (None, instance):
            return True
    return False


def room_devices(room_ids: list[str], devices: list[dict]) -> list[dict]:
    return [device for device in devices
            if (device.get("room_id") or device.get("room")) in room_ids]


def parse_command(text: str, state: dict) -> Plan:
    tokens = tokenize(text)
    if not tokens:
        return Plan("help", "Напишите команду, например: включи свет в спальне")
    devices = state.get("devices") or []
    rooms = state.get("rooms") or []
    scenarios = state.get("scenarios") or []

    if tokens[0] in HELP_WORDS:
        return Plan("help", HELP_TEXT)
    if tokens[0] in REFRESH_WORDS:
        return Plan("refresh", "Обновил состояние")

    if tokens[0] in SCENARIO_WORDS:
        query = [token for token in tokens[1:] if token not in STOP_WORDS]
        stems = [stem(token) for token in query]
        exact = [s for s in scenarios
                 if [stem(w) for w in tokenize(s.get("name") or "")] == stems]
        found = exact or [s for s in scenarios
                          if stems and all(any(q == t or t.startswith(q)
                                               for t in [stem(w) for w in tokenize(s.get("name") or "")])
                                           for q in stems)]
        if len(found) == 1:
            return Plan("scenario", f"Запускаю сценарий «{found[0].get('name')}»",
                        scenario=found[0])
        if not found:
            return Plan("error", "Сценарий не найден. Скажите «запусти Лето» или откройте список сценариев.")
        return Plan("error", "Подходит несколько сценариев: "
                    + ", ".join(s.get("name", "?") for s in found))

    on = tokens[0] in ON_WORDS
    off = tokens[0] in OFF_WORDS
    rest = tokens[1:] if (on or off or tokens[0] in MAKE_WORDS) else list(tokens)

    relative_hint = None
    instance = None
    mode_value = None
    color_value = None
    scene_value = None
    number = None

    for token in rest:
        if token in INSTANCE_WORDS:
            instance, hint = INSTANCE_WORDS[token]
            relative_hint = hint or relative_hint
        if token in MODE_VALUES:
            mode_value = MODE_VALUES[token]
        if token in COLOR_NAMES:
            color_value = COLOR_NAMES[token]
            instance = "rgb"
        if token in SCENE_NAMES:
            scene_value = SCENE_NAMES[token]
            instance = "scene"
        if token.startswith("#") and len(token) >= 4:
            color_value = token
            instance = "rgb"

    for token in rest:
        cleaned = token.replace("%", "").replace("°", "")
        if re.fullmatch(r"[+-]?\d+(\.\d+)?", cleaned):
            number = float(cleaned) if "." in cleaned else int(cleaned)
            break

    keywords = set(INSTANCE_WORDS) | set(MODE_VALUES) | set(COLOR_NAMES) | set(SCENE_NAMES)
    keywords |= ON_WORDS | OFF_WORDS | STOP_WORDS | ALL_WORDS | set(TYPE_WORDS) | MAKE_WORDS
    keywords |= {"на", "пожалуйста", "свет"}
    name_stems = [stem(token) for token in rest
                  if token not in keywords
                  and not re.fullmatch(r"[+-]?\d+(\.\d+)?%?", token.replace("°", ""))]
    name_stems += [stem(token) for token in rest if token in TYPE_WORDS]
    target_tokens = [token for token in rest
                     if token not in keywords
                     and not re.fullmatch(r"[+-]?\d+(\.\d+)?%?", token.replace("°", ""))]
    query_stems = [stem(token) for token in target_tokens if stem(token)]
    wants_all = any(token in ALL_WORDS for token in rest)
    type_filter = next((TYPE_WORDS[token] for token in rest if token in TYPE_WORDS), None)

    exact_hits = [device for device in devices
                  if name_stems and any(sorted(name_stems) == sorted(stems)
                                        for stems in device_stems(device))]

    targets: list[dict] = []
    room_ids = match_rooms(query_stems, rooms)
    if exact_hits:
        targets = exact_hits
    elif room_ids:
        targets = room_devices(room_ids, devices)
        remaining = [s for s in query_stems
                     if not any(any(s == r or r.startswith(s) or s.startswith(r)
                                    for r in [stem(w) for w in tokenize(room.get("name") or "")])
                                for room in rooms if room.get("id") in room_ids)]
        if remaining:
            narrowed = match_devices(remaining, targets)
            if narrowed:
                targets = narrowed
    elif wants_all and not query_stems:
        targets = devices
    else:
        targets = match_devices(query_stems, devices)

    if type_filter:
        by_type = [d for d in targets if str(d.get("type") or "").startswith(type_filter)]
        if by_type:
            targets = by_type
        elif not targets:
            targets = [d for d in devices if str(d.get("type") or "").startswith(type_filter)]
        type_stems = [stem(token) for token in rest if token in TYPE_WORDS]
        if len(targets) > 1 and type_stems:
            narrowed = match_devices(type_stems, targets)
            if narrowed:
                targets = narrowed

    if not targets:
        if not query_stems and not type_filter:
            if instance:
                candidates = [d for d in devices if has_capability(d, instance)]
                if instance == "temperature":
                    candidates = candidates or [d for d in devices if has_capability(d, "temperature_k")]
                if candidates:
                    targets = candidates
                else:
                    return Plan("error", "Не понял, с каким устройством работать. "
                                         "Например: включи свет в спальне")
            else:
                return Plan("error", "Не понял, с каким устройством работать. "
                                     "Например: включи свет в спальне")
        else:
            return Plan("error", f"Не нашёл устройство «{' '.join(target_tokens)}». "
                                 "Откройте «Помощь» для примеров.")

    actions: list[dict] = []
    if on or off:
        targets = [d for d in targets if has_capability(d, "on")]
        if not targets:
            return Plan("error", "У этих устройств нет включения/выключения.")
        actions = [{"instance": "on", "value": on}]
    elif scene_value:
        targets = [d for d in targets if has_capability(d, "scene")]
        if not targets:
            return Plan("error", "Эти устройства не поддерживают световые сцены.")
        actions = [{"instance": "scene", "value": scene_value}]
    elif color_value:
        colored = [d for d in targets if has_capability(d, "rgb")]
        if colored:
            actions = [{"instance": "rgb", "value": color_value}]
            targets = colored
        else:
            hsv_targets = [d for d in targets if has_capability(d, "hsv")]
            if hsv_targets:
                hue, saturation, brightness = hex_to_hsv(color_value)
                actions = [{"instance": "hsv",
                            "value": {"h": hue, "s": saturation, "v": brightness}}]
                targets = hsv_targets
            else:
                warm = [d for d in targets if has_capability(d, "temperature_k")]
                if not warm:
                    return Plan("error", "Эти устройства не поддерживают цвет.")
                kelvin = COLOR_TO_KELVIN.get(color_value, 4500)
                actions = [{"instance": "temperature_k", "value": kelvin}]
                targets = warm
    elif mode_value:
        instance_name, value = mode_value
        targets = [d for d in targets if has_capability(d, instance_name)]
        if not targets:
            return Plan("error", f"Эти устройства не поддерживают режим «{instance_name}».")
        actions = [{"instance": instance_name, "value": value}]
    elif instance:
        candidates = [d for d in targets if has_capability(d, instance)]
        if not candidates and instance == "temperature":
            candidates = [d for d in targets if has_capability(d, "temperature_k")]
            if candidates:
                instance = "temperature_k"
        if not candidates:
            return Plan("error", f"Эти устройства не поддерживают «{instance}».")
        targets = candidates
        if instance == "open" and relative_hint == "close":
            actions = [{"instance": "open", "value": 0}]
        elif instance == "temperature_k" and relative_hint in {"up", "down"} and number is None:
            warm = relative_hint == "up"
            actions = [{"instance": "temperature_k", "value": 2700 if warm else 6500}]
        elif relative_hint in {"up", "down"} and number is None:
            step = 10
            actions = [{"instance": instance, "relative": True,
                        "value": step if relative_hint == "up" else -step}]
        else:
            if number is None:
                return Plan("error", f"Укажите значение для «{instance}», например "
                                     f"{instance}=50 или «{instance} 50».")
            actions = [{"instance": instance, "value": number,
                        **({"relative": True} if relative_hint in {"up", "down"} or
                           (isinstance(number, (int, float)) and number < 0
                            and instance in {"brightness", "volume"}) else {})}]
    elif number is not None:
        targets = [d for d in targets if has_capability(d, "temperature")]
        if not targets:
            return Plan("error", "Не понял, что сделать с числом. Например: кондиционер 22.")
        actions = [{"instance": "temperature", "value": number}]
    else:
        return Plan("error", "Не понял команду. Примеры: «включи свет в спальне», "
                             "«яркость лента 50», «кондиционер 22», «запусти Лето».")

    names = ", ".join(device.get("name") or "?" for device in targets[:4])
    if len(targets) > 4:
        names += f" и ещё {len(targets) - 4}"
    description = ", ".join(
        f"{action['instance']}={action['value']}" for action in actions)
    return Plan("action", f"{names}: {description}", targets=targets, actions=actions)


HELP_TEXT = """Примеры команд:
• включи свет в спальне — все устройства с питанием в комнате
• выключи всё — весь дом
• яркость лента 50 — яркость в процентах
• ярче на 20 / тише на 10 — относительное изменение
• громкость телевизор 30, канал 5
• температура кондиционер 22 или просто «кондиционер 22»
• кондиционер тепло / прохлада / осушение
• скорость кондиционер высокий
• цвет лампа красный или цвет лента #ff00aa
• сцена лента свеча / кино / ночь
• запусти Лето — сценарий из Дома с Алисой
• обнови — перечитать состояние"""
