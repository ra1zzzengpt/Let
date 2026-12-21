# Гайд для агентов: виджеты Let

Этот файл описывает добавление и изменение **виджетов рабочего стола** в
`dots/hyprland`. Запросы пользователя имеют приоритет над этим гайдом.
Перед изменениями прочитай текущую реализацию: она может развиваться после
написания документа. Не смешивай виджеты рабочего стола с Waybar popup и
циферблатом Wear OS.

## Как устроен интерфейс

Путь пользователя: Settings (**Super+I** или отдельная кнопка **Settings** в Waybar) → **Desktop widgets** / **Lock screen** → редактор.
В редакторе выбирают тип из списка и нажимают **Add**. Виджеты перемещаются
мышью; нижний правый угол меняет **единый масштаб**, а не ширину и высоту
независимо. **Save** сохраняет, **Cancel / Esc** отменяет, **Remove / Delete**
удаляет выбранный виджет. Существующие типы и идентификаторы нужно сохранять.

Обычные виджеты — прозрачные GTK layer-shell поверхности слоя **BOTTOM**,
выше обоев и ниже окон. Их input region пуст: они не забирают клики.
Редактор — отдельная поверхность **OVERLAY** выбранного монитора с клавиатурным
фокусом. Не меняй эти свойства при добавлении нового типа.

## Где менять код

| Файл | Назначение |
| --- | --- |
| `dots/hyprland/config/hypr/material/widgets.py` | GTK-приложение, выбор монитора, редактор, отрисовка и жизненный цикл |
| `dots/hyprland/config/hypr/material/widget_layout.py` | Реестр `SPECS`, валидация, пропорции, масштаб, сохранение |
| `dots/hyprland/config/hypr/material/widget_metrics.py` | CPU, GPU, RAM, диск и батарея; сбор в рабочем потоке |
| `dots/hyprland/config/hypr/material/widget_audio.py` | Жизненный цикл CAVA, чтение системного аудиовыхода |
| `dots/hyprland/config/waybar/weather.py` | Погода по существующей конфигурации пользователя |
| `dots/hyprland/config/waybar/palettes.py` | Цветовые схемы оболочки |
| `dots/hyprland/config/waybar/popups.py` | GTK-layer-shell popup-окна Waybar: volume, brightness, календарь, power и др. |
| `dots/hyprland/material-update.json` | Список файлов для применения в активные дотсы |
| `dots/hyprland/apply-material.py` | Безопасное применение с резервной копией, сохранением личных настроек и перезапуском renderer |
| `dots/hyprland/tests/test_widgets.py` | Тесты состояния и геометрии |

## Добавление типа

1. Добавь стабильный ключ в `widget_layout.SPECS`: `(название, базовая ширина,
   базовая высота)` в логических пикселях. Список **Add** строится из этого
   реестра автоматически. Не переименовывай существующие ключи.
2. Для обычной системной метрики добавь ключ в `widget_metrics.KINDS` и метод
   `<ключ>_sample()` в `Metrics`. Возвращай `record(value, detail, fraction)`:
   `fraction` — число 0…1 или `None`, если процент неприменим/неизвестен.
   Общая отрисовка `draw_metric` подходит для большинства метрик.
3. Для особого визуального типа добавь `draw_<имя>` в `Surface` и явную ветку
   в `Surface.draw`. Передаваемые размеры — базовые размеры из `SPECS`:
   общий код уже применяет равномерное масштабирование Cairo.
4. Если нужны данные, подключи источник в `Widgets.sync_data` и очистку в
   `shutdown`. Блокирующее чтение, сеть и subprocess выполняй вне GTK-потока;
   результаты возвращай через `GLib.idle_add`. Не обновляй Gtk из worker.
5. Новый конфигурационный файл добавь в `material-update.json` со значением
   `null`. Зависимости установки объявляй в `installers/let/core.py`.
   Пользовательское состояние туда не включай.
6. Добавь тесты поведения, обнови `dots/hyprland/README.md` и этот гайд, если
   меняется архитектура или контракт расширения.

## Геометрия и оформление

Используй `layouts.fit(item, screen)` при отображении старой раскладки и
`layouts.resize(item, screen, dx, dy)` для изменения размера. `screen` —
логические размеры монитора. Масштаб ограничен `MIN_SCALE=0.7` и
`MAX_SCALE=2.0`; границы экрана имеют приоритет даже на небольшом мониторе.
Пропорции задаются `SPECS`, а не отношением сохранённых нормализованных `w/h`.

Состояние хранит нормализованные `x`, `y`, `w`, `h`, `rotation` (0…360°) и
стабильный `id`. Поворот задаётся в редакторе кнопками ⟲/⟳ или клавишами `[`/`]`
и применяется в `Surface.draw` вокруг центра виджета; в lock-раскладке и
Hyprlock-рендере он не используется.
Не используй начальный размер GTK-окна для создания виджета: до Wayland configure
он может быть 200×200. Используй `Surface.size()`, читающий геометрию монитора.

У виджетов **нет сплошных подложек и декоративных карточек**. Допустимы сами
индикаторы, контуры, иконки и мягкая обводка текста для читаемости на обоях.
Рамка выделения и ручка масштаба показываются только в редакторе.
Цвета бери из `self.app.colors`, соблюдая структуру `palettes.PALETTES`.
Отрисовка должна оставаться корректной на минимальном и максимальном масштабе.

Живые фигуры перечислены в `LIVE_KINDS` и перерисовываются таймером
`Widgets.ensure_animation`. Material You `cookie`-фигуры (4/6/7/9/12 сторон),
`puffy` и `sunny` рисуются через `rounded_polygon`/`flower` в `draw_material` и
медленно вращаются. Для новой живой фигуры достаточно добавить ключ в `SPECS` и
`LIVE_KINDS` и ветку отрисовки; тесты `test_widget_animation.py` проверяют, что
кадры меняются и фон остаётся прозрачным.

## Данные и производительность

Собирай данные только если соответствующий тип присутствует на подключённом
экране или в редакторе. Системные показатели обновляются приблизительно раз
в пять секунд, погода — раз в десять минут, часы — на границе минуты.
CAVA запускается только при наличии визуализатора и выключается после удаления
последнего. Не создавай второй сборщик для каждого экземпляра одного типа.

Не выдумывай показания: показывай `—`, «Unavailable» или «No battery» при
отсутствии устройства/данных. Для GPU различай общую загрузку устройства и
загрузку **доступных пользовательских DRM-клиентов**. Последняя не гарантирует
полного охвата всех процессов. Дедуплицируй DRM fdinfo по `drm-pdev` и
`drm-client-id`, используй дельты счётчиков и учитывай capacity движка.
Справочник: https://docs.kernel.org/gpu/drm-usage-stats.html

Не считывай аргументы или окружение чужих процессов, не запускай sudo ради
виджета. Используй `subprocess` со списком аргументов и тайм-аутом. Для аудио
разрешён монитор **выхода**, не микрофон. Не включай слышимый тестовый звук:
можно использовать отдельный PulseAudio null sink и удалить его после теста.

## Состояние, проверки и применение

Раскладки находятся в `$XDG_STATE_HOME/homelet/widgets.json` (по умолчанию
`~/.local/state/homelet/widgets.json`). Изменения редактора до Save существуют
только в памяти. `save_monitor` атомарно заменяет файл и сохраняет раскладки
остальных мониторов; отключённые экраны не удаляются.

Для тестов используй временный `widget_layout.STATE`, отдельный application ID
и собственные окна. Не перезаписывай раскладку пользователя ради скриншота.
Проверяй добавление, выбор, перемещение, масштаб, удаление, Save/Cancel и
поведение при изменении размера монитора. Для визуальной проверки можно
отрисовать собственное preview-окно через `Gtk.Widget.draw` в Cairo surface.
Не разблокируй пользовательскую сессию для проверки и не отправляй ей ввод.
Останавливай тестовые приложения, потоки CAVA и временные источники звука.

Типовые проверки из корня репозитория:

```sh
python3 dots/hyprland/tests/test_widgets.py
python3 dots/hyprland/tests/test_widget_metrics.py
python3 dots/hyprland/tests/test_material.py
python3 scripts/check.py
git diff --check
python3 dots/hyprland/apply-material.py --check
```

Если задача включает применение к текущему рабочему столу, после проверок:

```sh
python3 dots/hyprland/apply-material.py
hyprctl configerrors
```

Применение перезапускает renderer, поэтому не используй его посреди
пользовательской несохранённой правки редактора. Не заменяй конфигурационные
каталоги целиком: они могут быть симлинками на установленный release и содержать
личные бинды, масштаб монитора, погоду и секреты. При конфликте обновлятора
разбери конкретное различие и сохрани личные настройки.

Шрифт Bubble поставляется с SIL OFL в `hypr/material/FONT-LICENSE.txt`.
Сохраняй лицензию при переносе шрифта. Не добавляй ключи подписи APK, локальное
состояние пользователя и дампы процессов в Git.

## Trailers коммита

Trailers `Co-authored-by` необязательны. Модель сама выбирает из списка ниже
только те, которые соответствуют реальным участникам работы над конкретным
коммитом. Если подходящих нет, оставь коммит без этих trailers.

```
Co-authored-by: Claude <noreply@anthropic.com>
Co-authored-by: Codex <codex@openai.com>
Co-authored-by: chatgpt-codex-connector[bot] <199175422+chatgpt-codex-connector[bot]@users.noreply.github.com>
Co-authored-by: opencode-agent[bot] <opencode-agent[bot]@users.noreply.github.com>
Co-authored-by: OpenCode <66570915+anomalyco@users.noreply.github.com>
Co-authored-by: Cursor <cursoragent@cursor.com>
Co-authored-by: Copilot <copilot@github.com>
Co-authored-by: GitHub Copilot <noreply@github.com>
Co-authored-by: gemini-code-assist[bot] <176961590+gemini-code-assist[bot]@users.noreply.github.com>
Co-authored-by: gemini-cli <218195315+gemini-cli@users.noreply.github.com>
```

## Живые формы и обработка обоев

Декоративные типы `sparkles`, `bloom`, `orbit` перечислены в `LIVE_KINDS`.
`draw_live` строит форму из Cairo-контуров; фаза зависит от монотонного времени
и стабильного ID виджета. Общий таймер `animation_timer` работает около 30 fps
только при наличии живых форм или перехода показателей. `ensure_animation`
управляет его жизненным циклом; `animate` инвалидирует только области этих
виджетов. При удалении последней формы таймер останавливается; `shutdown`
также его удаляет. Не создавай отдельный таймер на каждый виджет.

`metric_fraction` интерполирует настоящие показания за 0.8 секунды. Не заменяй
`None` нулём и не меняй частоту сбора данных ради анимации.

`wallpaper_library` хранит неизменённую копию `source.png` и производную
`current.png`. Режим `effect` в settings.json: `original`, `mono`, `theme`.
`apply_image` меняет источник, `refresh_effect` только перерисовывает его.
Обе операции сериализованы файловой блокировкой и атомарно заменяют PNG.
`transform` используется и для миниатюр. Не применяй следующий фильтр к уже
обработанному `current.png`, кроме однократной миграции старого состояния.
Цветовая схема вызывает обновление через `palettes.apply`; конвертация идёт
в worker, не в GTK-потоке. Источник, избранное и папки пользователя не являются
ресурсами репозитория и не должны попадать в коммит.

## Редактор блокировки и живые виджеты в Hyprlock

`widgets.py lock-edit` открывает отдельный редактор. `Surface.lock` определяет
режим; `widget_layout.ALL_SPECS` объединяет обычные виджеты и `LOCK_SPECS`
(password/date/user/hint). Desktop использует только `SPECS`. Для общей геометрии
используй `ALL_SPECS`. Сохранение блокировки идёт через `lock_layout.save` в
`lock-widgets.json`, а не в desktop `widgets.json`. Не удаляй и не дублируй
пароль: `ensure_password` гарантирует ровно одно поле на монитор.

`Surface.draw_item` — общий renderer для редактора и PNG на блокировке.
`lock_layout.prepare` создаёт native конфиги и начальные кадры заранее.
Размеры и позиции умножаются на дробный масштаб монитора. Cairo использует
координаты от верхнего края, Hyprlock — от нижнего; для top alignment смещение
Y отрицательное. Поле пароля и подписи остаются native, с zindex выше изображений.
Предпросмотр пароля никогда не принимает ввод. Новый декоративный тип доступен
на блокировке автоматически через общий renderer.

`lock_session.py` сразу запускает Hyprlock с подготовленным конфигом, затем
независимый `lock_widgets.py`. Worker обновляет PNG атомарно, используя те же
сборщики данных и CAVA (только системный output monitor), не создаёт окон и не
касается PAM. Supervisor останавливает worker после завершения locker; worker
также завершится при исчезновении supervisor. Сбой worker не снимает блокировку.
Не запускай GTK overlay вместо session-lock surface.

Патч `tools/material-lock.patch` меняет только renderer и конфигурацию изображений:
`reload_time_ms` (минимум 50 ms) и `general:transition_color`. Stock fallback
конфиг не должен содержать этих параметров. Маркер `lock-widgets-v1` создаётся
рядом с локальным бинарником только после установки соответствующей сборки.
Не меняй PAM, input handling или момент захвата/освобождения session lock ради
анимации. Проверяй native конфиг и ввод тестовых символов в отдельном вложенном
Hyprland; никогда не вводи пароль и не разблокируй настоящую сессию пользователя.

Дополнительные проверки: `tests/test_lock_layout.py`, `tests/test_widget_animation.py`.
При изменении native патча собери бинарник и проверь анимацию, обновление кадров,
позиции при fractional scale и отсутствие ошибок разбора конфигурации.

## Settings и статичные формы

`settings.py` — отдельное GTK Application-окно, не layer-shell popup. Плоское меню и поиск используют один реестр `settings_search.GROUPS`.
Звук и анимация — `system`, клавиатура и тачпад — `input`, таймер блокировки — `lockscreen`. `settings_backend.py` делает узкие изменения конфигурации, сохраняет бэкапы Waybar и проверяет применённый scale. Блокирующие изменения выполняй через `Settings.work`; не обращайся к Gtk из
worker (сними значение контрола до запуска потока). `--install-launcher`
работает без графического интерфейса и создаёт desktop entry текущего пользователя.

`keybinds.py` управляет пользовательскими биндами: пишет
`~/.local/state/homelet/keybinds.json` и генерирует `keybinds.lua`, который
загружает `material/bindings.lua` при каждом разборе конфига. Monitor,
host rules и stock-бинды не переписываются. `add`/`update`/`remove` делают
`hyprctl reload`, проверяют `configerrors` и откатываются к предыдущему
состоянию, если Hyprland не принял комбинацию. `update` сохраняет ID бинда.
Stock-бинды парсятся в `stock_binds()`: для `exec_cmd` берётся команда, для
остальных диспетчеров сохраняется исходное Lua-действие. Override stock-бинда
хранит `source` и `action`, а сгенерированный файл делает `hl.unbind` перед
`hl.bind`; disabled-запись оставляет только `hl.unbind`, поэтому удаление
override возвращает stock-биндинг. `source`/`action` валидируются, в subprocess
идёт список
аргументов.

`system_settings.py` управляет базовыми опциями сессии. Touchpad и motion
рендерятся в `~/.local/state/homelet/system.lua`, который `settings.lua`
загружает последним. Таймаут блокировки читается из живого `hypridle.conf` и
меняется только в listener с `on-timeout = loginctl lock-session`; остальные
listener и personal-настройки сохраняются. Изменения делают `hyprctl reload` и
перезапуск Hypridle, а при ошибке конфигурации возвращают все затронутые файлы.

`display_settings.lua` загружается перед monitor/host rules, копирует исходные
правила и накладывает только сохранённый scale. `homelet_set_scale` используется
из `hyprctl eval`. Не переписывай host.lua и не собирай shell-команду из имени
монитора. Имена и числа валидируются; в subprocess передаётся список аргументов.
Личные overrides в state, не в репозитории. Тестируй смену масштаба и reload в
отдельном вложенном Hyprland, сохраняя масштаб текущего рабочего стола пользователя.

`STATIC_KINDS` — неподвижные фигуры, `LIVE_KINDS` — анимированные. Обе группы
рисуются через общий `Surface.draw_live`, но только LIVE запускает таймер.
Новые типы добавляются в `SPECS`; галерея Settings строится из этого реестра.
Команды `widgets.py edit <kind>` и `widgets.py lock-edit <kind>` открывают выбор
монитора, затем добавляют экземпляр в несохранённую раскладку. При открытом
редакторе другого режима показывается существующая правка, без её потери.

Проверки Settings: `tests/test_settings.py`, `tests/test_widget_animation.py`,
тесты updater и установщика. При изменении README сохраняй актуальные ссылки
на компоненты и гайд Wear Installer 2. Главный README — английский обзор проекта.

## Let Settings and Material contours

Settings displays the Let name; internal homelet paths and application IDs remain stable.
The Shapes gallery combines static and animated shapes. Per-instance `animated` is
persisted by `widget_layout.normalize`; missing values retain legacy defaults.
`pixel_shapes.json` holds normalized MaterialShapes cubic contours; attribution
and Apache-2.0 terms are in SHAPES-SOURCES.txt and SHAPES-LICENSE.txt.
`Surface.draw_live` uses these same contours on desktop and lock screen.
Settings has separate GitHub, Weather, Server and Dev session pages.
`waybar/popup_position.py` captures monitor-local click coordinates for GTK and
Fuzzel menus; GTK placement is updated when the popup changes size.
Installer prompts cover installation choices; personal widget data is configured afterward.

## Information feeds

`widget_feeds.py` maps information kinds to shared GitHub/server/network/uptime
feeds. `Feeds.sync` starts at most one worker per requested family; results return
via the injected GLib dispatcher. `stop` ignores late results. Desktop and lock
workers both stop feeds on exit. Server requests use existing `server_status`
configuration; GitHub reuses `github_activity` and labels contribution levels
accurately. `Surface.draw_information` draws all new types without card backgrounds.
The calendar uses the existing minute redraw. Keep preview contexts free of network
requests: missing feeds render an explicit waiting state.

## System drawer

Waybar's power button opens `homelet-system-panel`, a right-anchored layer surface
animated by Hyprland. `system_panel.py` reads Mako active/history buffers in a
worker while open; `notification_history.py` normalizes them without saving
message bodies. Only explicit gestures or clicks dismiss notifications.
Scope hidden history IDs to the current D-Bus session and Mako owner. Keep
the top-right close button separate from card actions.
Settings has a separate `custom/settings` button and SVG mini-logo. Power actions
retain explicit confirmation; cancel returns to the drawer's action tiles.

`quick_settings.py` shares the system drawer's scroll area with notifications.
Poll devices independently only while open. Keep service calls off GTK and
flush pending slider writes on close. Test radio, VPN, volume, brightness and
media actions with mocks; never toggle the user's devices for validation.

## Widget feedback

`typing_sound.attach_window` handles dynamically created GTK controls. The
full-outline pulse in `button_wave.py` follows the Animations switch, not the sound
switch. Test it in an offscreen GTK window. `button_sample` selects a fixed
preset or an imported private `button-custom.wav` in state, never a command.
Keep both Serpantinum WAVs with their source notice and license. Use mocked
playback and temporary state for sound tests.

## Panel layout editor

`material/panel_editor.py` keeps its drag-and-drop draft in memory. Only Save writes the three top-level Waybar module lists, preserving module definitions and nested groups. Compare the original layout before saving to detect concurrent edits; back up and roll back on reload errors. Preview and Cancel must never write configuration.

## Clipboard history

`hypr/clipboard.sh` starts independently locked text/image wl-paste watchers using the existing Cliphist database. Super+C opens `waybar/clipboard_popup.py` through the shared popup application. `clipboard_history.py` decodes before copying, preserves common image MIME types and stores pins as private content-addressed files. Never read or print the user's clipboard contents during tests: use an isolated temporary database and mock wl-copy. GTK previews and actions run in workers, with late preview results ignored after filtering or closing.

## Network panel

`connections.py wifi` opens the shared GTK popup; Bluetooth retains its existing menu. `wifi_status.py` parses escaped nmcli fields, prefers the active AP when deduplicating networks and samples local adapter counters. `wifi_popup.py` queries in a worker only while open. Passwords travel through stdin, never argv/files/logs; errors must not include raw command output. Test connections and radio actions with mocks; never disrupt the user's connection for validation.

Material password feedback in `tools/material-lock.patch` uses per-position birth timestamps in the native password-field renderer. Fresh shapes settle into identical circular dots and stop requesting frames after 420 ms. Do not retain or inspect password characters for artwork. The `✦` format marks this native renderer; generated stock fallback removes the marker and uses standard dots. Validate typing/deletion only in a nested compositor, with synthetic text and without submitting authentication.

The Ethernet view uses `network_flows.py` (worker only) and `network_map.py`
(GTK only). Keep IP lookup offline, never log or persist socket endpoints,
and clearly mark simulated paths. Use synthetic TCP_INFO and NetworkManager
samples in tests. Rebuild the atlas with `tools/network_atlas.py`; preserve
DB-IP attribution and update `NETWORK-SOURCES.txt` with each new snapshot.

## Bluetooth panel

`bluetooth_status.py` reads BlueZ ObjectManager state and optional pactl audio profiles in workers. `bluetooth_agent.py` registers an application-scoped KeyboardDisplay agent, never the default agent. Accept pairing requests only from the BlueZ owner for the explicitly selected device; numeric comparison and authorization require a user click. Reject pending requests and unregister on close. Discovery must release only this application's scan lease. Tests use an isolated D-Bus service and synthetic devices; do not pair, disconnect or change audio profiles on real devices during verification.

## Audio mixer

`audio_mixer.py` queries sinks/playback streams through pactl JSON. `audio_popup.py` coalesces slider writes by target and serializes them outside GTK. Keep controls alive during polling so a drag is not interrupted; flush the last requested value on close using the application hold/release lifecycle. Output changes move only streams on the old default when the user enables that option. Validate against a silent temporary null sink, clean it up, and preserve the real default output.

`github_activity` keeps its existing widget ID but now includes recent commits in a 560×460 base layout. The extra `commits` feed runs only when this kind is requested, independently of the contribution calendar, and uses `github_commits.load` for a shared ten-minute cache with stale fallback. Preserve transparent widget backgrounds and readable commit titles at minimum scale.

## Battery panel

`battery_status.py` reads UPower's display battery and physical power-supply batteries through D-Bus. Prefer UPower time estimates; derive energy/rate estimates only in charging/discharging states with valid measurements. Do not mix missing capacities into multi-battery health calculations. Power profiles support modern and legacy service names and revalidate availability before setting ActiveProfile. Tests may read real state but must mock profile changes, leaving the user's mode unchanged.


## Multiple outputs

`waybar/popup_position.py` owns transient output selection: capture Hyprland's
pointer output (focused output in gaps), resolve the GDK monitor by connector
before using coordinates, and close bound menus on monitor removal. Launcher,
wallpaper picker, panel popups and widget chooser share this path. Same-output
invocation toggles; invoking on another output recreates the menu there.
Widget layouts use connector names before coordinate matching so fractional
scale and output enumeration changes do not switch saved layouts.

## Activity, dashboards and Waybar motion

`waybar/app_activity.py` aggregates local foreground durations from the existing
`workspaces.py` publisher, never per output or per animation frame. Tracking starts at login by default; Settings → App activity and Waybar share
the same persistent switch. Never override an explicit pause at startup. Use
a temporary DB and synthetic clients in tests, and never store titles or input. Changing tracking state invalidates buffered data. `activity_popup.py`
and the demand-driven `apps` widget feed read the same hourly aggregates.
Resolve names and icons via `activity_apps.py` in the reader, never in the
publisher. Keep GTK icon loading on the main thread. `activity_chart.py`
shares hourly squares between the 480×380 transparent widget and the centered
Waybar dashboard; only the dashboard handles clicks and per-app filtering.
`github_dashboard.py` uses shared public caches and fetches optional tabs only
on selection. Stub network calls in tests and ignore late GTK results on close.

Build `tools/waybar_motion.c` through `tools/waybar_motion.py`; never commit
compiled libraries. Test the CFFI draw path by building `tests/check_waybar_motion.c`
with `pkg-config --cflags --libs gtk+-3.0 json-glib-1.0` and `-lm`. Run the test
with an isolated `XDG_STATE_HOME` and GTK display. Preserve the native click
handler and restore GTK rendering once each short animation completes.
