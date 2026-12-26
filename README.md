# Yandex Smart Home CLI

Небольшой CLI для управления своим Яндекс Умным домом через официальный API
[`api.iot.yandex.net`](https://yandex.ru/dev/dialogs/smart-home/doc/ru/concepts/platform-protocol):
список устройств и датчиков, включение/выключение, яркость, цвет, режимы,
группы и запуск сценариев «Дома с Алисой».

Только стандартная библиотека Python 3.9+, зависимостей нет.

## Получение токена

1. Открыть https://oauth.yandex.ru/client/new/ и выбрать тип
   **«Для доступа к API или отладки»**.
2. В поле «Доступ к данным» вписать права (именно руками, из списка их не выбрать):
   - `iot:view` — чтение дома и датчиков;
   - `iot:control` — управление устройствами и сценариями.
3. Redirect URI: `https://oauth.yandex.ru/verification_code`.
4. Создать приложение, скопировать `ClientID` и открыть:

```
https://oauth.yandex.ru/authorize?response_type=token&client_id=ВАШ_CLIENT_ID
```

5. Нажать «Разрешить» — токен появится в адресной строке после `#access_token=`.
   Яндекс его не хранит, сохранить сразу.

Токен передаётся одним из способов: флаг `--token`, переменная окружения
`YANDEX_IOT_TOKEN`, файл `.yandex_token` в текущей папке (в git не попадает).

```powershell
$env:YANDEX_IOT_TOKEN = "y0_..."
```

## Команды

| Команда | Что делает |
| --- | --- |
| `info` | полный снимок дома: комнаты, устройства, их состояния, сценарии |
| `devices [--room X] [--online]` | компактный список устройств с фильтрами || `device <имя\|id>` | состояние одного устройства и его умения |
| `on <имя\|id>` / `off <имя\|id>` | включить / выключить |
| `set <имя\|id> <функция>=<значение> ...` | задать одну или несколько функций |
| `group <имя\|id> <действия>` | действие на группу устройств |
| `scenarios` | список сценариев с ID и признаком активности |
| `scenario <имя\|id>` | запустить сценарий |
| `raw <METHOD> <PATH> [--data JSON]` | произвольный запрос к API |

Устройство ищется по ID, точному имени, псевдониму или части имени.
Флаг `--json` (глобальный или после подкоманды) печатает сырой ответ API.

## Примеры

```powershell
python yandex_smart_home.py info
python yandex_smart_home.py devices --room Гостиная --online
python yandex_smart_home.py on "Свет в гостиной"
python yandex_smart_home.py set Лампа brightness=40 temperature_k=3400
python yandex_smart_home.py set Телевизор volume=-10        # тише на 10
python yandex_smart_home.py set Лампа scene=candle rgb=#ff8800 hsv=255,100,50
python yandex_smart_home.py set Кондиционер thermostat=heat fan_speed=high
python yandex_smart_home.py group "Свет гостиная" off
python yandex_smart_home.py scenario Уходим
python yandex_smart_home.py --json raw GET /v1.0/user/info
```

Поддерживаемые функции в `set` (по умолчанию приводятся к нужному типу):

- `on_off`: `on`, `off` (или `on=true`)
- `range`: `brightness`, `temperature`, `volume`, `channel`, `humidity`, `open`;
  значение с `+`/`-` отправляется как относительное (`relative: true`)
- `color_setting`: `rgb` (`#ff8800` или `255,136,0`), `hsv` (`255,100,50`),
  `temperature_k` (кельвины), `scene` (`candle`, `night`, `movie`, `party` и др.)
- `mode`: `thermostat`, `fan_speed`, `swing`, `program`, `input_source`,
  `work_speed`, `cleanup_mode`, `tea_mode`, `coffee_mode`, `dishwashing`,
  `ventilation_mode`, `heat`
- `toggle`: `mute`, `pause`, `backlight`, `oscillation`, `keep_warm`,
  `controls_locked`, `ionization`

## Ответы и ошибки

Результат действия возвращается по каждому устройству с
`action_result.status` = `DONE` или `ERROR` (+ `error_code`); HTTP 200 сам по
себе не означает, что команда выполнилась. Для групп результат приходит
отдельно по каждому устройству.

Коды выхода: `0` — успех, `1` — ошибка API (401/403/404 и т.п. с подсказкой),
`2` — ошибка ввода (нет токена, неизвестная функция, неактивный сценарий).

`request_id` из ответов печатается всегда — с ним поддержка Яндекса разбирает
инциденты.

Онлайн-статус устройства (`online`/`offline`) есть только в ответе
`GET /v1.0/devices/{id}`: в `user/info` этого поля нет, поэтому `devices --online`
опрашивает устройства параллельно (несколько секунд на большой дом).

## Чего этим API нельзя

- Создавать и редактировать устройства, комнаты, сценарии — только читать и запускать.
- Управлять самой Алисой (голос, диалог, музыка) — такого публичного API нет.
- Получать push-уведомления об изменениях: вебхуков нет, изменения отслеживаются
  опросом `info`/`device` с учётом `last_updated`.

## Тесты

```powershell
python -m unittest discover -s tests -v
```

Тесты поднимают локальный HTTP-сервер-заглушку и проверяют разбор ответов,
построение действий, поиск по имени/псевдониму и обработку ошибок; сеть и
настоящий токен не нужны.
