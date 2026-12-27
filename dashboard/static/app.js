const TYPE_LABELS = {
  "devices.types.light": "Свет",
  "devices.types.socket": "Розетка",
  "devices.types.switch": "Выключатель",
  "devices.types.thermostat.ac": "Кондиционер",
  "devices.types.thermostat": "Термостат",
  "devices.types.media_device.tv": "Телевизор",
  "devices.types.media_device": "Медиа",
  "devices.types.sensor.climate": "Датчик климата",
  "devices.types.sensor": "Датчик",
  "devices.types.hub": "Пульт",
  "devices.types.smart_speaker.yandex.station.plum": "Станция",
  "devices.types.smart_speaker.yandex.station.midi": "Станция",
  "devices.types.smart_speaker.yandex.station": "Станция",
  "devices.types.smart_speaker": "Колонка",
  "devices.types.vacuum_cleaner": "Пылесос",
  "devices.types.humidifier": "Увлажнитель",
  "devices.types.purifier": "Очиститель",
  "devices.types.cooking.kettle": "Чайник",
};

const PROPERTY_LABELS = {
  temperature: ["Температура", "°C"],
  humidity: ["Влажность", "%"],
  battery_level: ["Заряд", "%"],
  pressure: ["Давление", "мм"],
  illumination: ["Освещённость", "лк"],
  co2_level: ["CO₂", "ppm"],
  power: ["Мощность", "Вт"],
  voltage: ["Напряжение", "В"],
  amperage: ["Ток", "А"],
  signal_level: ["Сигнал", ""],
  water_level: ["Вода", "%"],
  pm2_5_density: ["PM2.5", "мкг"],
};

const INSTANCE_LABELS = {
  brightness: "Яркость",
  volume: "Громкость",
  temperature: "Температура",
  channel: "Канал",
  humidity: "Влажность",
  open: "Открытие",
};

const MODE_LABELS = {
  thermostat: { heat: "Тепло", cool: "Прохлада", auto: "Авто", dry: "Осушение", fan_only: "Вентиляция" },
  fan_speed: { low: "Низкая", medium: "Средняя", high: "Высокая", auto: "Авто" },
  swing: { auto: "Авто", vertical: "Вертикально", horizontal: "Горизонтально" },
  program: {},
  input_source: {},
  work_speed: {},
  cleanup_mode: {},
  tea_mode: {},
};

const INSTANCE_TITLES = {
  on: "Питание",
  thermostat: "Режим",
  fan_speed: "Скорость",
  swing: "Поток воздуха",
  program: "Программа",
  input_source: "Источник",
  work_speed: "Скорость",
  cleanup_mode: "Уборка",
  tea_mode: "Чай",
  ventilation_mode: "Вентиляция",
  mute: "Звук",
  pause: "Пауза",
  backlight: "Подсветка",
  oscillation: "Поворот",
  keep_warm: "Подогрев",
  controls_locked: "Блокировка",
  ionization: "Ионизация",
  channel: "Канал",
  open: "Открытие",
  humidity: "Влажность",
};

const SCENE_TITLES = {
  candle: "Свеча", night: "Ночь", movie: "Кино", party: "Вечеринка",
  reading: "Чтение", rest: "Отдых", romance: "Романтика", ocean: "Океан",
  neon: "Неон", alice: "Алиса", lava_lamp: "Лава лампа", inactive: "Неактивный",
  alarm: "Тревога", dinner: "Ужин", fantasy: "Фантазия", garland: "Гирлянда",
  jungle: "Джунгли", siren: "Сирена",
};

const DAYS = {
  monday: "Пн", tuesday: "Вт", wednesday: "Ср", thursday: "Чт",
  friday: "Пт", saturday: "Сб", sunday: "Вс",
};

const WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday"];
const ALL_DAYS = [...WEEKDAYS, "saturday", "sunday"];

const CAP_TITLES = {
  on_off: "питание",
  range: "значение",
  mode: "режим",
  color_setting: "цвет",
  toggle: "переключатель",
  quasar: "колонка",
  zigbee_node: "zigbee",
};

const QUASAR_ACTIONS = {
  music_play: "включить музыку",
  stop_everything: "остановить воспроизведение",
  tts: "сказать фразу",
  text_action: "выполнить команду",
  volume: "громкость",
};

function formatDays(days) {
  if (!days || days.length === ALL_DAYS.length) return "каждый день";
  if (days.length === WEEKDAYS.length && WEEKDAYS.every((d) => days.includes(d))) {
    return "по будням";
  }
  if (days.length === 2 && days.includes("saturday") && days.includes("sunday")) {
    return "по выходным";
  }
  return days.map((day) => DAYS[day] || day).join(", ");
}

function formatTime(seconds) {
  const total = Number(seconds) || 0;
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  return `${String(hours).padStart(2, "0")}:${String(minutes).padStart(2, "0")}`;
}

function describeTrigger(entry) {
  const trigger = entry.trigger || {};
  const value = trigger.value || {};
  if (trigger.type === "scenario.trigger.voice") {
    return { when: "Голос / Алиса", what: `фраза «${value}»` };
  }
  if (trigger.type === "scenario.trigger.timetable") {
    const condition = value.condition || {};
    const inner = condition.value || {};
    if (condition.type === "solar") {
      const solar = inner.solar === "sunset" ? "закат" : "восход";
      const offset = Number(inner.offset) || 0;
      const shift = offset === 0 ? "" :
        offset > 0 ? ` + ${Math.round(offset / 60)} мин` : ` − ${Math.round(-offset / 60)} мин`;
      return { when: formatDays(inner.days_of_week), what: `${solar}${shift}` };
    }
    return {
      when: formatDays(value.days_of_week || inner.days_of_week),
      what: `в ${formatTime(value.time_offset ?? inner.time_offset)}`,
    };
  }
  if (trigger.type === "scenario.trigger.property") {
    const condition = value.condition || {};
    const device = (value.trigger_value_device || {}).name || "датчик";
    let comparison = "изменение";
    if (condition.lower_bound !== undefined) comparison = `≥ ${condition.lower_bound}`;
    if (condition.upper_bound !== undefined) comparison = `≤ ${condition.upper_bound}`;
    if (condition.lower_bound !== undefined && condition.upper_bound !== undefined) {
      comparison = `${condition.lower_bound}…${condition.upper_bound}`;
    }
    const unit = value.instance === "temperature" ? " °C" :
      value.instance === "humidity" ? " %" : "";
    return {
      when: device,
      what: `${instanceLabel(value.instance || "свойство")} ${comparison}${unit}`,
    };
  }
  return { when: trigger.type || "условие", what: JSON.stringify(value).slice(0, 120) };
}

const MODE_VALUE_LABELS = {
  heat: "тепло", cool: "прохлада", auto: "авто", dry: "осушение",
  fan_only: "вентиляция", low: "низкая", medium: "средняя", high: "высокая",
  vertical: "вертикально", horizontal: "горизонтально",
};

const INSTANCE_RU = {
  on: "питание",
  amperage: "ток",
  voltage: "напряжение",
  pressure: "давление",
  battery_level: "заряд",
  signal_level: "сигнал",
  temperature: "температура",
  brightness: "яркость",
  volume: "громкость",
  channel: "канал",
  humidity: "влажность",
  open: "открытие",
  fan_speed: "скорость",
  thermostat: "режим",
  swing: "поток воздуха",
  program: "программа",
  input_source: "источник",
  work_speed: "скорость работы",
  cleanup_mode: "режим уборки",
  tea_mode: "режим чая",
  temperature_k: "температура света",
  scene: "световая сцена",
  rgb: "цвет",
  hsv: "цвет",
};

function instanceLabel(instance) {
  return INSTANCE_RU[instance] || instance;
}

function modeLabel(value) {
  return MODE_VALUE_LABELS[value] || value;
}

function describeCapability(cap) {
  const instance = (cap.parameters || {}).instance;
  const state = cap.state || {};
  const raw = state.value;
  const capType = (cap.type || "").replace("devices.capabilities.", "");

  if (capType === "on_off") {
    return raw === true ? "включить" : raw === false ? "выключить" : "питание";
  }
  if (capType.startsWith("quasar")) {
    const action = QUASAR_ACTIONS[instance] || instance || "команда";
    if (instance === "music_play") {
      const text = (raw || {}).search_text;
      return text ? `${action}: «${text}»` : action;
    }
    if (instance === "tts") {
      const text = (raw || {}).text;
      return text ? `сказать: «${text.trim()}»` : action;
    }
    if (instance === "text_action") {
      return `команда Алисе: «${raw}»`;
    }
    if (instance === "volume") {
      const value = (raw || {}).value;
      const relative = (raw || {}).relative;
      return relative ? `громкость ${value > 0 ? "+" : ""}${value}` : `громкость ${value}`;
    }
    return action;
  }
  if (capType === "range") {
    if (raw && typeof raw === "object") {
      const relative = raw.relative ? ` (${raw.value > 0 ? "+" : ""}${raw.value})` : "";
      return `${instanceLabel(instance)} → ${raw.value}${relative}`;
    }
    return `${instanceLabel(instance)} → ${raw}`;
  }
  if (capType === "mode") {
    return `${instanceLabel(instance)} → ${modeLabel(raw)}`;
  }
  if (capType === "color_setting") {
    if (raw && typeof raw === "object") {
      return `цвет h${raw.h} s${raw.s} v${raw.v}`;
    }
    if (instance === "temperature_k") {
      return `температура света → ${raw}K`;
    }
    if (instance === "scene") {
      return `световая сцена → ${raw}`;
    }
    return `${instanceLabel(instance)} → ${raw}`;
  }
  if (capType === "toggle") {
    return `${instanceLabel(instance)} ${raw ? "вкл" : "выкл"}`;
  }
  if (capType === "zigbee_node") {
    return "";
  }
  return `${instanceLabel(instance || capType)} → ${typeof raw === "object" ? JSON.stringify(raw) : raw}`;
}

function describeStep(step) {
  const rows = [];
  const parameters = step.parameters || {};
  if ((step.type || "").startsWith("scenarios.steps.actions")) {
    (parameters.items || []).forEach((item) => {
      const value = item.value || {};
      const deviceName = value.name || value.id || "устройство";
      const actions = [];
      (value.capabilities || []).forEach((cap) => {
        const text = describeCapability(cap);
        if (text) actions.push(text);
      });
      (value.properties || []).forEach((prop) => {
        const text = describeCapability(prop);
        if (text) actions.push(text);
      });
      const label = item.type === "step.action.item.group" ? "группа" : "устройство";
      rows.push({ when: `${label}: ${deviceName}`, what: actions.join(", ") || "без действий" });
    });
  } else if ((step.type || "").includes("delay")) {
    rows.push({ when: "пауза", what: `${parameters.value || parameters.seconds || "?"} с` });
  } else {
    rows.push({ when: step.type || "шаг", what: JSON.stringify(parameters).slice(0, 120) });
  }
  return rows;
}

function scenarioLogic(scenario) {
  const triggers = (scenario.triggers || []).map(describeTrigger);
  const steps = (scenario.steps || []).flatMap(describeStep);
  const notifications = [];
  if (scenario.notifications && scenario.notifications.push) {
    notifications.push({ when: "Пуш", what: "уведомление на телефон" });
  }
  return { triggers, steps, notifications };
}
const COLORS = ["#ffd447", "#ff7043", "#ff4d6d", "#c77dff", "#5b8cff", "#00d4c8", "#8dff6b", "#ffffff"];

let state = { devices: [], rooms: [], scenarios: [], household: "Мой дом" };
let localRules = [];
let busy = new Set();
let editingRule = null;

const DAY_LABELS = {
  monday: "Пн", tuesday: "Вт", wednesday: "Ср", thursday: "Чт",
  friday: "Пт", saturday: "Сб", sunday: "Вс",
};
const DAY_ORDER = Object.keys(DAY_LABELS);

const OP_LABELS = {
  ">": "больше", ">=": "≥", "<": "меньше", "<=": "≤", "==": "=", "!=": "≠",
};

const el = (tag, cls, text) => {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
};

const capOf = (device, kind, instance) =>
  (device.capabilities || []).find(
    (cap) => cap.type === `devices.capabilities.${kind}` &&
      (!instance || (cap.parameters || {}).instance === instance || !(cap.parameters || {}).instance)
  );

const stateOf = (cap) => (cap && cap.state) || {};

const propValue = (device, instance) => {
  const prop = (device.properties || []).find((p) => (p.parameters || {}).instance === instance);
  const value = prop && (prop.state || {}).value;
  return typeof value === "number" ? value : null;
};

async function loadRules() {
  const response = await fetch("/api/rules");
  if (response.status === 401) {
    showAuthGate();
    return;
  }
  if (!response.ok) throw new Error("не удалось загрузить правила");
  const data = await response.json();
  localRules = data.rules || [];
  renderRules();
}
function ruleConditionText(rule) {
  const condition = rule.condition || {};
  if (condition.type === "schedule") {
    const schedule = rule.schedule || {};
    const days = (schedule.days || []).length === 7
      ? "каждый день"
      : (schedule.days || []).map((d) => DAY_LABELS[d] || d).join(", ");
    return `${days} в ${schedule.time || "—"} (${schedule.tz || "Europe/Moscow"})`;
  }
  const device = state.devices.find((d) => d.id === condition.device_id);
  const name = device ? device.name : "датчик не выбран";
  return `${name}: ${instanceLabel(condition.instance || "")} ${OP_LABELS[condition.op] || condition.op} ${condition.value}`;
}

function renderRules() {
  const host = document.getElementById("rules");
  const counter = document.getElementById("rules-count");
  host.replaceChildren();
  const enabled = localRules.filter((rule) => rule.enabled).length;
  counter.textContent = localRules.length
    ? `${localRules.length} правил · ${enabled} включено`
    : "пока нет правил — создайте первое";
  if (!localRules.length) {
    const empty = el("div", "rule-card off");
    empty.append(el("div", "rule-main", "Правила работают локально в дашборде: условие + действия через API."));
    host.append(empty);
    return;
  }
  localRules.forEach((rule) => {
    const card = el("button", "rule-card" + (rule.enabled ? "" : " off"));
    const main = el("div", "rule-main");
    main.append(el("div", "rule-name", rule.name));
    main.append(el("div", "rule-cond", ruleConditionText(rule)));
    card.append(main);
    const matched = (rule.evaluation || {}).matched;
    const state_ = el("span", "rule-state" + (matched ? " hit" : rule.enabled ? " on" : ""),
      !rule.enabled ? "выключено" : matched ? "условие выполнено" : "ждёт");
    card.append(state_);
    card.onclick = () => openRuleDialog(rule);
    host.append(card);
  });
}

async function loadState({ silent = false } = {}) {
  if (!silent) document.getElementById("summary").textContent = "загрузка…";
  const response = await fetch("/api/state");
  if (response.status === 401) {
    document.body.classList.remove("loading");
    showAuthGate();
    return;
  }
  if (!response.ok) throw new Error((await response.json().catch(() => ({}))).error || "не удалось получить состояние");
  state = await response.json();
  document.body.classList.remove("loading");
  document.getElementById("auth-gate")?.remove();
  render();
  if (localRules.length) renderRules();
}

function showAuthGate() {
  if (document.getElementById("auth-gate")) return;
  const gate = el("div", "auth-gate");
  gate.id = "auth-gate";
  const card = el("form", "auth-card");
  card.append(el("h2", null, "Нужен ключ доступа"));
  card.append(el("p", "muted",
    "Дашборд открыт наружу, поэтому требует ключ. Его задал владелец при запуске сервера."));
  const input = el("input");
  input.type = "password";
  input.placeholder = "ключ доступа";
  input.autocomplete = "current-password";
  const submit = el("button", "primary", "Войти");
  submit.type = "submit";
  const error = el("div", "rule-test bad");
  card.append(input, submit, error);
    card.onsubmit = async (event) => {
    event.preventDefault();
    const response = await fetch("/api/auth", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ key: input.value }),
    });
    if (response.ok) {
      gate.remove();
      await loadState();
      loadRules().catch(() => {});
    } else {
      error.textContent = "Неверный ключ";
      input.select();
    }
  };
  gate.append(card);
  document.body.append(gate);
  input.focus();
}

function render() {
  const online = state.devices.filter((d) => d.online === "online").length;
  document.getElementById("household").textContent = state.household;
  document.getElementById("summary").textContent =
    `${state.devices.length} устройств · ${online} онлайн · ${state.rooms.length} комнат · ${state.scenarios.length} сценариев`;
  const workspaceSummary = document.getElementById("workspace-summary");
  if (workspaceSummary) {
    const enabledRules = localRules.filter((rule) => rule.enabled).length;
    workspaceSummary.textContent =
      `${state.devices.length} устройств · ${online} онлайн · ` +
      `${enabledRules} правил включено`;
  }
  renderScenarios();
  renderScripts();
  renderRooms();
}

function renderScripts() {
  const host = document.getElementById("scripts");
  const counter = document.getElementById("scripts-count");
  host.replaceChildren();
  const scenarios = state.scenarios || [];
  const active = scenarios.filter((s) => s.is_active).length;
  counter.textContent = `${scenarios.length} всего · ${active} активны`;
  scenarios.forEach((scenario) => {
    const card = el("button", "script" + (scenario.is_active ? "" : " inactive"));
    card.classList.toggle("inactive", !scenario.is_active);
    card.title = scenario.is_active
      ? `«${scenario.name}» — показать условия и запустить`
      : `«${scenario.name}» — неактивен, только просмотр логики`;
    card.append(el("span", "script-name", scenario.name));
    card.append(el("span", "script-go", scenario.is_active ? "логика" : "неактивен"));
    card.onclick = () => openScenario(scenario);
    host.append(card);
  });
}

function fillRules(host, rows, emptyText) {
  host.replaceChildren();
  if (!rows.length) {
    const item = el("li", "rule");
    item.append(el("span", "when", emptyText));
    host.append(item);
    return;
  }
  rows.forEach((row) => {
    const item = el("li", "rule");
    if (row.when) item.append(el("b", null, row.when), document.createTextNode(" — "));
    item.append(document.createTextNode(row.what));
    host.append(item);
  });
}

function openScenario(scenario) {
  const logic = scenarioLogic(scenario);
  document.getElementById("dialog-title").textContent = scenario.name;
  document.getElementById("dialog-status").textContent = scenario.is_active
    ? "Сценарий активен — его можно запустить вручную"
    : "Сценарий выключен в Доме с Алисой, запуск недоступен";
  fillRules(document.getElementById("dialog-triggers"), logic.triggers,
    "Без условий — запускается только вручную");
  fillRules(document.getElementById("dialog-steps"), logic.steps, "Нет действий");
  fillRules(document.getElementById("dialog-notify"), logic.notifications, "Без уведомлений");

  const runButton = document.getElementById("dialog-run");
  runButton.disabled = !scenario.is_active;
  runButton.textContent = scenario.is_active ? "Запустить" : "Неактивен";
  document.getElementById("dialog-hint").textContent = scenario.is_active
    ? "Запустит сценарий в вашем доме"
    : "";
  document.getElementById("dialog-curl-panel").hidden = true;
  document.getElementById("dialog-curl-code").textContent = "";

  runButton.onclick = async () => {
    runButton.disabled = true;
    try {
      await runScenario(scenario);
      const curl = document.getElementById("curl-code").textContent;
      if (curl) {
        document.getElementById("dialog-curl-code").textContent = curl;
        document.getElementById("dialog-curl-panel").hidden = false;
      }
    } finally {
      runButton.disabled = !scenario.is_active;
    }
  };

  document.getElementById("scenario-dialog").showModal();
}

function renderScenarios() {
  const host = document.getElementById("scenarios");
  host.replaceChildren();
  state.scenarios.forEach((scenario) => {
    const chip = el("button", "chip" + (scenario.is_active ? "" : " inactive"));
    chip.append(el("span", "dot"), document.createTextNode(scenario.name));
    chip.disabled = !scenario.is_active;
    chip.onclick = () => runScenario(scenario);
    host.append(chip);
  });
}

function renderRooms() {
  const host = document.getElementById("rooms");
  host.replaceChildren();
  const groups = new Map();
  state.devices.forEach((device) => {
    const key = device.room || "Без комнаты";
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(device);
  });
  [...groups.entries()]
    .sort((a, b) => a[0].localeCompare(b[0], "ru"))
    .forEach(([room, devices]) => {
      const section = el("section");
      const title = el("h2", "room-title", room);
      title.append(el("span", "count", `${devices.length}`));
      const grid = el("div", "grid");
      devices.forEach((device) => grid.append(renderCard(device)));
      section.append(title, grid);
      host.append(section);
    });
}

function renderCard(device) {
  const card = el("article", "card" + (device.online === "online" ? " live" : ""));
  device.card = card;
  const head = el("div", "card-head");
  const info = el("div");
  info.append(el("div", "card-name", device.name));
  const meta = el("div", "card-type", TYPE_LABELS[device.type] || device.type.replace("devices.types.", ""));
  info.append(meta);
  head.append(info);

  const power = capOf(device, "on_off");
  if (power) {
    const toggle = el("button", "toggle");
    toggle.setAttribute("role", "switch");
    toggle.setAttribute("aria-checked", String(Boolean(stateOf(power).value)));
    toggle.setAttribute("aria-label", `Питание ${device.name}`);
    toggle.onclick = () => sendActions(device, [{ instance: "on", value: !stateOf(power).value }]);
    head.append(toggle);
  } else {
    const badge = el("span", "badge " + (device.online || "unknown"),
      device.online === "online" ? "онлайн" : device.online === "offline" ? "офлайн" : "?");
    head.append(badge);
  }
  card.append(head);

  const controls = [];
  (device.capabilities || []).forEach((cap) => {
    const kind = cap.type.replace("devices.capabilities.", "");
    const instance = (cap.parameters || {}).instance;
    if (kind === "range" && instance) controls.push(renderRange(device, cap, instance));
    if (kind === "mode" && instance) controls.push(renderMode(device, cap, instance));
    if (kind === "color_setting") controls.push(renderColor(device, cap));
    if (kind === "toggle" && instance) controls.push(renderToggle(device, cap, instance));
  });
  controls.filter(Boolean).forEach((node) => card.append(node));

  const readouts = renderReadouts(device);
  if (readouts) card.append(readouts);
  if (!power && !controls.length && !readouts) {
    card.append(el("div", "card-type", "Нет доступных команд — устройство только для чтения"));
  }
  return card;
}

function renderRange(device, cap, instance) {
  const wrap = el("div", "control");
  const current = stateOf(cap).value;
  const range = (cap.parameters || {}).range || { min: 0, max: 100 };
  const label = el("div", "control-label");
  label.append(el("span", null, INSTANCE_TITLES[instance] || INSTANCE_LABELS[instance] || instance));
  const value = el("b", null, current === null || current === undefined ? "—" : String(current));
  label.append(value);
  const slider = el("input");
  slider.type = "range";
  slider.min = range.min ?? 0;
  slider.max = range.max ?? 100;
  slider.step = range.precision || 1;
  slider.value = current ?? range.min ?? 0;
  slider.oninput = () => { value.textContent = slider.value; };
  slider.onchange = () => sendActions(device, [{ instance, value: Number(slider.value) }]);
  wrap.append(label, slider);
  return wrap;
}

function renderMode(device, cap, instance) {
  const wrap = el("div", "control");
  const label = el("div", "control-label");
  label.append(el("span", null, INSTANCE_TITLES[instance] || INSTANCE_LABELS[instance] || instance));
  const row = el("div", "segmented");
  const modes = (cap.parameters || {}).modes || [];
  const current = stateOf(cap).value;
  modes.forEach((mode) => {
    const names = MODE_LABELS[instance] || {};
    const button = el("button", "seg" + (mode.value === current ? " active" : ""),
      names[mode.value] || mode.value);
    button.onclick = () => sendActions(device, [{ instance, value: mode.value }]);
    row.append(button);
  });
  wrap.append(label, row);
  return wrap;
}

function renderColor(device, cap) {
  const wrap = el("div", "control");
  const params = cap.parameters || {};
  const current = stateOf(cap).value;

  if (params.color_model || Array.isArray(params.color_model)) {
    const label = el("div", "control-label");
    label.append(el("span", null, "Цвет"));
    const swatches = el("div", "swatches");
    COLORS.forEach((hex) => {
      const swatch = el("button", "swatch");
      swatch.style.background = hex;
      swatch.title = hex;
      swatch.onclick = () => sendActions(device, [{ instance: "rgb", value: hex }]);
      swatches.append(swatch);
    });
    wrap.append(label, swatches);
  }

  if (params.temperature_k) {
    const range = el("div", "control");
    const label = el("div", "control-label");
    label.append(el("span", null, "Температура света"));
    const value = el("b", null, current && current > 100 ? `${current}K` : "—");
    label.append(value);
    const slider = el("input");
    slider.type = "range";
    slider.min = params.temperature_k.min || 2000;
    slider.max = params.temperature_k.max || 6500;
    slider.step = 100;
    slider.value = current && current > 100 ? current : 4500;
    slider.oninput = () => { value.textContent = `${slider.value}K`; };
    slider.onchange = () => sendActions(device, [{ instance: "temperature_k", value: Number(slider.value) }]);
    range.append(label, slider);
    wrap.append(range);
  }

    if (params.color_scene) {
    const label = el("div", "control-label");
    label.append(el("span", null, "Сцены"));
    const row = el("div", "segmented");
    const scenes = (params.color_scene.scenes || []).filter((scene) => scene && scene.id);
    const current = stateOf(cap).value;
    scenes.forEach((scene) => {
      const button = el("button", "seg" + (scene.id === current ? " active" : ""),
        scene.name || SCENE_TITLES[scene.id] || scene.id);
      button.title = scene.id;
      button.onclick = () => sendActions(device, [{ instance: "scene", value: scene.id }]);
      row.append(button);
    });
    wrap.append(label, row);
  }
  if (!wrap.childElementCount) return null;
  return wrap;
}

function renderToggle(device, cap, instance) {
  const wrap = el("div", "control");
  const label = el("div", "control-label");
  label.append(el("span", null, INSTANCE_TITLES[instance] || INSTANCE_LABELS[instance] || instance));
  const row = el("div", "segmented");
  [["Вкл", true], ["Выкл", false]].forEach(([text, flag]) => {
    const button = el("button", "seg" + (Boolean(stateOf(cap).value) === flag ? " active" : ""), text);
    button.onclick = () => sendActions(device, [{ instance, value: flag }]);
    row.append(button);
  });
  wrap.append(label, row);
  return wrap;
}

function renderReadouts(device) {
  const items = [];
  (device.properties || []).forEach((prop) => {
    const instance = (prop.parameters || {}).instance;
    const value = (prop.state || {}).value;
    if (instance === undefined || value === null || value === undefined) return;
    const [label, unit] = PROPERTY_LABELS[instance] || [instance, ""];
    if (instance === "signal_level" && typeof value !== "number") return;
    const rounded = typeof value === "number" ? Math.round(value * 10) / 10 : value;
    items.push([label, `${rounded}${unit ? " " + unit : ""}`]);
  });
  if (!items.length) return null;
  const row = el("div", "readouts");
  items.slice(0, 4).forEach(([label, value]) => {
    const box = el("div", "readout", label);
    box.append(el("b", null, value));
    row.append(box);
  });
  return row;
}

async function postJson(url, body) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || "ошибка запроса");
  return data;
}

function resultSummary(result) {
  const devices = (result && result.devices) || [];
  const failures = [];
  devices.forEach((device) => {
    (device.capabilities || []).forEach((cap) => {
      const status = ((cap.state || {}).action_result || {}).status;
      if (status && status !== "DONE") failures.push((cap.state || {}).instance || cap.type);
    });
  });
  if (failures.length) return { ok: false, text: `Не выполнилось: ${failures.join(", ")}` };
  return { ok: true, text: "Выполнено" };
}

async function sendActions(device, actions) {
  if (busy.has(device.id)) return;
  busy.add(device.id);
  device.card?.classList.add("pending");
  const description = actions.map((a) => `${a.instance}=${a.value}`).join(", ");
  const line = log(`${device.name}: ${description}`, null, "выполняется…");
  try {
    const data = await postJson("/api/device", { id: device.id, actions });
    const summary = resultSummary(data.result);
    log(`${device.name}: ${description}`, summary.ok ? "ok" : "err", summary.text, line);
    toast(summary.ok ? `${device.name}: ${summary.text}` : summary.text, !summary.ok);
    showCurl(`${device.name}: ${description}`, data.curl);
    await loadState({ silent: true });
  } catch (error) {
    log(`${device.name}: ${description}`, "err", error.message, line);
    toast(error.message, true);
  } finally {
    busy.delete(device.id);
  }
}

async function runScenario(scenario) {
  try {
    const data = await postJson("/api/scenario", { id: scenario.id });
    log(`Сценарий «${scenario.name}» запущен`, "ok");
    toast(`Сценарий «${scenario.name}» запущен`);
    showCurl(`Сценарий «${scenario.name}»`, data.curl);
  } catch (error) {
    toast(error.message, true);
  }
}

function showCurl(title, curl) {
  if (!curl) return;
  document.getElementById("curl-title").textContent = title;
  document.getElementById("curl-code").textContent = curl;
  document.getElementById("curl-panel").hidden = false;
}

const HINTS = [
  "включи свет в спальне",
  "выключи всё",
  "яркость лента 50",
  "ярче на 20",
  "кондиционер 22",
  "кондиционер тепло",
  "цвет лампа красный",
  "сцена лента кино",
  "громкость телевизор 30",
  "запусти Лето",
];

function renderHints() {
  const host = document.getElementById("hints");
  host.replaceChildren();
  HINTS.forEach((text) => {
    const chip = el("button", "hint", text);
    chip.onclick = () => {
      const input = document.getElementById("command");
      input.value = text;
      input.focus();
    };
    host.append(chip);
  });
}

function log(command, kind, extra, handle) {
  const host = document.getElementById("log");
  const line = handle || el("div", "line");
  line.className = "line" + (kind ? " " + kind : "");
  line.replaceChildren();
  if (command) line.append(el("span", "cmd", "› " + command));
  if (extra) line.append(el("span", null, extra));
  if (!handle) host.append(line);
  host.scrollTop = host.scrollHeight;
  while (host.children.length > 80) host.firstChild.remove();
  return line;
}

function toast(message, isError = false) {
  const host = document.getElementById("toasts");
  const node = el("div", "toast" + (isError ? " error" : ""), message);
  host.append(node);
  while (host.children.length > 3) host.firstChild.remove();
  setTimeout(() => node.remove(), 4200);
}

async function runCommand(text) {
  const trimmed = text.trim();
  if (!trimmed) return;
  log(trimmed);
  try {
    const data = await postJson("/api/command", { text: trimmed });
    if (data.kind === "error") {
      log("", "err", data.message);
      toast(data.message, true);
      return;
    }
    if (data.kind === "help") {
      (data.lines || data.message.split("\n")).forEach((line) => log(null, null, line));
      return;
    }
    if (data.kind === "scenario") {
      log("", "ok", data.message);
      toast(data.message);
      showCurl(data.message, data.curl);
      await loadState({ silent: true });
      return;
    }
    const summary = resultSummary(data.result);
    log("", summary.ok ? "ok" : "err", `${data.message} — ${summary.text}`);
    toast(summary.ok ? `${data.message} — ${summary.text}` : summary.text, !summary.ok);
    showCurl(data.message, data.curl);
    await loadState({ silent: true });
  } catch (error) {
    log("", "err", error.message);
    toast(error.message, true);
  }
}

document.getElementById("curl-close").addEventListener("click", () => {
  document.getElementById("curl-panel").hidden = true;
});

document.getElementById("curl-toggle").addEventListener("click", () => {
  const panel = document.getElementById("curl-panel");
  const collapsed = panel.classList.toggle("collapsed");
  document.getElementById("curl-toggle").setAttribute("aria-expanded", String(!collapsed));
});

const WORKSPACE_KEY = "dash_workspace_collapsed";

function setWorkspaceCollapsed(collapsed, persist = true) {
  const workspace = document.getElementById("workspace");
  const toggle = document.getElementById("workspace-toggle");
  workspace.classList.toggle("collapsed", collapsed);
  toggle.setAttribute("aria-expanded", String(!collapsed));
  if (persist) {
    try {
      localStorage.setItem(WORKSPACE_KEY, collapsed ? "1" : "0");
    } catch (error) {
      /* private mode: state just won't persist */
    }
  }
}

document.getElementById("workspace-toggle").addEventListener("click", () => {
  const workspace = document.getElementById("workspace");
  setWorkspaceCollapsed(!workspace.classList.contains("collapsed"));
});

try {
  setWorkspaceCollapsed(localStorage.getItem(WORKSPACE_KEY) === "1", false);
} catch (error) {
  /* ignore unavailable storage */
}

const USEFUL_PROPERTIES = new Set([
  "temperature", "humidity", "battery_level", "pressure", "illumination",
  "co2_level", "pm1_density", "pm2.5_density", "pm10_density", "tvoc",
  "water_level", "power", "voltage", "amperage", "food_level",
]);

function propertyInstances(device) {
  if (!device) return [];
  const seen = new Set();
  const out = [];
  (device.properties || []).forEach((prop) => {
    const instance = (prop.parameters || {}).instance;
    if (!instance || seen.has(instance)) return;
    if (prop.type && prop.type.includes("event")) return;
    if (instance === "signal_level") return;
    seen.add(instance);
    out.push({ instance, unit: (prop.parameters || {}).unit || "" });
  });
  return out;
}

function sensorDevices() {
  return state.devices.filter((device) => propertyInstances(device).length > 0);
}

function controlInstances(device) {
  if (!device) return [];
  const out = [];
  (device.capabilities || []).forEach((cap) => {
    const kind = (cap.type || "").replace("devices.capabilities.", "");
    const instance = (cap.parameters || {}).instance;
    if (kind === "on_off") out.push({ instance: "on", hint: "включить / выключить" });    if (kind === "range" && instance) out.push({ instance, hint: "число" });
    if (kind === "mode" && instance) {
      const modes = ((cap.parameters || {}).modes || []).map((m) => m.value);
      const labels = modes.map(modeLabel);
      const short = labels.length > 2
        ? `${labels.slice(0, 2).join(" / ")}…`
        : labels.join(" / ");
      out.push({ instance, hint: short, full: labels.join(" / ") });
    }
    if (kind === "toggle" && instance) out.push({ instance, hint: "вкл / выкл" });
    if (kind === "color_setting") {
      out.push({ instance: "temperature_k", hint: "кельвины" });
      out.push({ instance: "rgb", hint: "#ff8800" });
    }
  });
  return out;
}

function fillSelect(select, options, selected) {
  select.replaceChildren();
  options.forEach(({ value, label, title }) => {
    const option = el("option", null, label);
    option.value = value;
    if (title) option.title = title;
    if (value === selected) option.selected = true;
    select.append(option);
  });
  if (options.length) select.title = (options.find((o) => o.value === selected) || options[0]).title || "";
}

function refreshRuleDevices(rule) {
  const condition = rule.condition || {};
  const devices = sensorDevices();
  const select = document.getElementById("rule-device");
  fillSelect(select, devices.map((d) => ({ value: d.id, label: `${d.room} · ${d.name}` })),
    condition.device_id || (devices[0] || {}).id);
  const device = devices.find((d) => d.id === select.value);
  const instances = propertyInstances(device);
  const instanceSelect = document.getElementById("rule-instance");
  fillSelect(instanceSelect,
    instances.map((i) => ({ value: i.instance, label: instanceLabel(i.instance) })),
    condition.instance || (instances[0] || {}).instance);
}

function refreshActionInstances() {
  const deviceSelect = document.getElementById("action-device");
  const device = state.devices.find((d) => d.id === deviceSelect.value);
  const instances = controlInstances(device);
  const instanceSelect = document.getElementById("action-instance");
  fillSelect(instanceSelect,
    instances.map((i) => ({ value: i.instance,
                            label: `${INSTANCE_TITLES[i.instance] || instanceLabel(i.instance)}`,
                            title: `${INSTANCE_TITLES[i.instance] || instanceLabel(i.instance)}` +
                                   ` — ${i.full || i.hint}` })),
    instances[0] && instances[0].instance);
  updateActionPlaceholder();
}

function updateActionPlaceholder() {
  const deviceSelect = document.getElementById("action-device");
  const device = state.devices.find((d) => d.id === deviceSelect.value);
  const instance = document.getElementById("action-instance").value;
  const match = controlInstances(device).find((i) => i.instance === instance);
  const input = document.getElementById("action-value");
  input.placeholder = match ? match.hint : "значение";
  input.title = match ? (match.full || match.hint) : "";
}

function renderRuleActions(actions) {
  const host = document.getElementById("rule-actions");
  host.replaceChildren();
  actions.forEach((action, index) => {
    const row = el("div", "rule-action");
    const device = state.devices.find((d) => d.id === action.device_id);
    row.append(el("span", null,
      `${device ? device.name : action.device_name || action.device_id}: ` +
      `${instanceLabel(action.instance)} → ${action.value}`));
    const remove = el("button", "ghost small", "удалить");
    remove.onclick = () => {
      actions.splice(index, 1);
      renderRuleActions(actions);
    };
    row.append(remove);
    host.append(row);
  });
  if (!actions.length) host.append(el("div", "rule-cond", "действий пока нет"));
}

function setRuleType(type) {
  document.querySelectorAll("#rule-type .seg").forEach((button) => {
    button.classList.toggle("active", button.dataset.type === type);
  });
  document.getElementById("rule-sensor-fields").hidden = type !== "sensor";
  document.getElementById("rule-schedule-fields").hidden = type !== "schedule";
}

function openRuleDialog(rule) {
  editingRule = rule ? JSON.parse(JSON.stringify(rule)) : {
    id: null, name: "Новое правило", enabled: false, cooldown_minutes: 30,
    condition: { type: "sensor", op: ">=", value: 28 },
    schedule: { time: "09:00", days: [...DAY_ORDER], tz: "Europe/Moscow" },
    actions: [],
  };
  document.getElementById("rule-title").textContent = rule
    ? `Правило: ${rule.name}` : "Новое правило";
  document.getElementById("rule-name").value = editingRule.name;
  document.getElementById("rule-enabled").value = String(!!editingRule.enabled);
  document.getElementById("rule-cooldown").value = editingRule.cooldown_minutes ?? 30;
  document.getElementById("rule-op").value = editingRule.condition.op || ">=";
  document.getElementById("rule-value").value = editingRule.condition.value ?? 28;
  document.getElementById("rule-time").value = editingRule.schedule.time || "09:00";
  document.getElementById("rule-tz").value = editingRule.schedule.tz || "Europe/Moscow";

  const daysHost = document.getElementById("rule-days");
  daysHost.replaceChildren();
  DAY_ORDER.forEach((day) => {
    const button = el("button", "seg" + ((editingRule.schedule.days || []).includes(day) ? " active" : ""),
      DAY_LABELS[day]);
    button.type = "button";
    button.dataset.day = day;
    button.onclick = () => button.classList.toggle("active");
    daysHost.append(button);
  });

  refreshRuleDevices(editingRule);
  setRuleType(editingRule.condition.type || "sensor");

  const deviceSelect = document.getElementById("action-device");
  fillSelect(deviceSelect, state.devices.map((d) => ({
    value: d.id, label: `${d.room} · ${d.name}`,
  })), (editingRule.actions[0] || {}).device_id);
  refreshActionInstances();
  renderRuleActions(editingRule.actions);

  document.getElementById("rule-delete").hidden = !rule;
  document.getElementById("rule-test").textContent = "";
  document.getElementById("rule-test").className = "rule-test";
  document.getElementById("rule-curl-panel").hidden = true;
  document.getElementById("rule-hint").textContent = rule
    ? `Изменения сохраняются в dashboard/rules.json`
    : "После сохранения правило появится в списке";
  document.getElementById("rule-dialog").showModal();
}

function collectRule() {
  const type = document.querySelector("#rule-type .seg.active")?.dataset.type || "sensor";
  const days = [...document.querySelectorAll("#rule-days .seg.active")]
    .map((button) => button.dataset.day);
  return {
    id: editingRule.id,
    name: document.getElementById("rule-name").value.trim() || "Без названия",
    enabled: document.getElementById("rule-enabled").value === "true",
    cooldown_minutes: Number(document.getElementById("rule-cooldown").value || 0),
    condition: {
      type,
      device_id: document.getElementById("rule-device").value,
      instance: document.getElementById("rule-instance").value,
      op: document.getElementById("rule-op").value,
      value: Number(document.getElementById("rule-value").value || 0),
    },
    schedule: {
      time: document.getElementById("rule-time").value || "09:00",
      days: days.length ? days : [...DAY_ORDER],
      tz: document.getElementById("rule-tz").value.trim() || "Europe/Moscow",
    },
    actions: editingRule.actions,
  };
}

document.getElementById("dialog-curl-copy").addEventListener("click", async (event) => {
  const button = event.currentTarget;
  const code = document.getElementById("dialog-curl-code").textContent;
  try {
    await navigator.clipboard.writeText(code);
    button.textContent = "Скопировано";
  } catch (error) {
    button.textContent = "Не удалось";
  }
  setTimeout(() => { button.textContent = "Копировать"; }, 1800);
});

document.getElementById("curl-copy").addEventListener("click", async (event) => {
  const button = event.currentTarget;
  const code = document.getElementById("curl-code").textContent;
  try {
    await navigator.clipboard.writeText(code);
    button.textContent = "Скопировано";
  } catch (error) {
    const range = document.createRange();
    range.selectNodeContents(document.getElementById("curl-code"));
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    button.textContent = "Выделено";
  }
  setTimeout(() => { button.textContent = "Копировать"; }, 1800);
});

document.getElementById("rule-new").addEventListener("click", () => openRuleDialog(null));

document.getElementById("rule-type").addEventListener("click", (event) => {
  const button = event.target.closest(".seg");
  if (button) setRuleType(button.dataset.type);
});

document.getElementById("rule-device").addEventListener("change", () => {
  const device = state.devices.find((d) => d.id === document.getElementById("rule-device").value);
  const instances = propertyInstances(device);
  fillSelect(document.getElementById("rule-instance"),
    instances.map((i) => ({ value: i.instance, label: instanceLabel(i.instance) })),
    (instances[0] || {}).instance);
});

document.getElementById("action-device").addEventListener("change", refreshActionInstances);
document.getElementById("action-instance").addEventListener("change", updateActionPlaceholder);

document.getElementById("action-add").addEventListener("click", () => {
  const deviceId = document.getElementById("action-device").value;
  const device = state.devices.find((d) => d.id === deviceId);
  const instance = document.getElementById("action-instance").value;
  const raw = document.getElementById("action-value").value.trim();
  if (!device || !instance) {
    toast("Выберите устройство и функцию", true);
    return;
  }
  let value = raw;
  if (raw === "") {
    value = instance === "on" ? true : instance === "rgb" ? "#ffd447" : 0;
  } else if (raw === "true" || raw === "false") {
    value = raw === "true";
  } else if (!Number.isNaN(Number(raw)) && instance !== "rgb" && instance !== "scene") {
    value = Number(raw);
  }
  editingRule.actions.push({
    device_id: deviceId, device_name: device.name, instance, value,
  });
  renderRuleActions(editingRule.actions);
  document.getElementById("action-value").value = "";
});

document.getElementById("rule-save").addEventListener("click", async () => {
  const payload = collectRule();
  if (!payload.actions.length) {
    toast("Добавьте хотя бы одно действие", true);
    return;
  }
  try {
    const data = await postJson("/api/rules", payload);
    localRules = data.rules || [];
    renderRules();
    document.getElementById("rule-dialog").close();
    toast(`Правило «${payload.name}» сохранено`);
  } catch (error) {
    toast(error.message, true);
  }
});

document.getElementById("rule-delete").addEventListener("click", async () => {
  if (!editingRule.id) return;
  try {
    const data = await postJson("/api/rules/delete", { id: editingRule.id });
    localRules = data.rules || [];
    renderRules();
    document.getElementById("rule-dialog").close();
    toast("Правило удалено");
  } catch (error) {
    toast(error.message, true);
  }
});

document.getElementById("rule-curl-copy").addEventListener("click", async (event) => {
  const button = event.currentTarget;
  try {
    await navigator.clipboard.writeText(document.getElementById("rule-curl-code").textContent);
    button.textContent = "Скопировано";
  } catch (error) {
    button.textContent = "Не удалось";
  }
  setTimeout(() => { button.textContent = "Копировать"; }, 1800);
});

document.getElementById("command-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = document.getElementById("command");
  const text = input.value;
  input.value = "";
  await runCommand(text);
});

document.getElementById("refresh").addEventListener("click", async (event) => {
  const icon = event.currentTarget.querySelector(".spin-target");
  icon.classList.add("spin");
  try {
    await fetch("/api/command", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: "обнови" }),
    });
    await loadState();
    log("обнови", "ok", "состояние перечитано");
  } catch (error) {
    toast(error.message, true);
  } finally {
    icon.classList.remove("spin");
  }
});

renderHints();
document.body.classList.add("loading");
const skeletonHost = document.getElementById("skeleton");
for (let index = 0; index < 6; index += 1) skeletonHost.append(el("div", "skeleton"));
loadState().catch((error) => {
  document.body.classList.remove("loading");
  toast(error.message, true);
});
loadRules().catch((error) => {
  if (!document.getElementById("auth-gate")) toast(error.message, true);
});
setInterval(() => loadState({ silent: true }).catch(() => {}), 60000);
setInterval(() => loadRules().catch(() => {}), 30000);
