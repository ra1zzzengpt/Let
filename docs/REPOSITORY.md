# Структура репозитория

```text
.
├── apps/devwidgets/      # Android: приложение, виджеты, тесты и APK
├── apps/docker-build/    # JetBrains: плагин сборки Docker из корня проекта
├── apps/jetbrains/      # Независимые плагины Icons, Screenshot, Project Tree, Code Replay, Commit Cards
├── apps/firefox/        # WebExtensions YouTube и Startpage, не CSS-темы браузера
├── apps/license-header/  # JetBrains: плагин шапки лицензии
├── apps/server-agent/    # Метрики сервера для Waybar: Docker и JSON API
├── dots/hyprland/        # Hyprland, Waybar, Kitty, Fuzzel, Mako, SDDM
├── themes/
│   ├── clion/           # Плагин и цветовая схема
│   ├── rustrover/       # Плагин и цветовая схема
│   ├── discord/         # Тема Vencord/Vesktop
│   ├── spotify/         # Тема Spicetify
│   ├── telegram/        # Desktop и Android
│   ├── zen/             # Интерфейс браузера и сайты
│   └── firefox/         # Интерфейс браузера и сайты
├── installers/let/      # Мастер установки, пример плана и тесты
├── scripts/             # Общие команды проверки и сборки тем
├── docs/                # Документация разработчика
├── .github/             # CI и шаблоны issues/PR
├── let.py               # CLI из корня
└── install.sh           # Основная точка входа
```

У каждого компонента собственный README. Темы держат исходники в `src/` или `chrome/`, а готовые установочные файлы — в `dist/`. DevWidgets использует обычную структуру `app/src/main/` для Android.

## Что хранится в Git

Исходники, тесты, документация, примеры настроек и текущие установочные файлы. `dist/` намеренно включён: Let должен работать из checkout без Android SDK или самостоятельной сборки тем. Архивы и APK помечены в `.gitattributes` как сгенерированные файлы.

SDK, `build/`, ключи `signing/`, Python-кэш, настройки редактора и личные конфиги исключены из Git. Образцы личных настроек имеют суффикс `.example.json` / `.example.lua`; Let генерирует рабочие значения вне репозитория. Старые APK и личный профиль, сохранённые при реорганизации, находятся локально в игнорируемой `.local/` и не входят в новый checkout.

## Перенос со старой структуры

| Было в корне | Теперь |
| --- | --- |
| `clion-monochrome/` | `themes/clion/` |
| `rustrover-monochrome/` | `themes/rustrover/` |
| `telegram-monochrome/` | `themes/telegram/` |
| `zen-monochrome/` | `themes/zen/` |
| `firefox-monochrome/` | `themes/firefox/` |
| `hyprland-monocrome/` | `dots/hyprland/` |
| `devwidgets/` | `apps/devwidgets/` |
| `homelet/` | `installers/let/` |

Основные команды — `bash install.sh` и `python3 let.py`. Старый `python3 homelet.py` остаётся совместимым входом. Пользовательские каталоги Let в XDG data/state, Android package ID, имена плагинов и папки CSS внутри браузерных профилей сохранены. Установленные через Let конфиги — отдельные копии, поэтому перемещение исходников их не затрагивает.

Если старая установка напрямую ссылалась на папку внутри этого checkout, потребуется переустановка через Let. Старый `dots/hyprland/uninstall.sh` оставлен для восстановления установок, сделанных прежним самостоятельным установщиком. Для Let используется `python3 let.py --restore`.

## Ребрендинг в Let

Публичное название проекта, интерфейсы, документация, баннер README и названия
новых сборок используют Let. Мастер установки находится в `installers/let/`.
Технические пути `homelet` в XDG data/state, ID приложений и плагинов, имена
ресурсов, переменные `HOMELET_*`, маркеры управляемых настроек и alias ключа
подписи сохранены для совместимости с существующими установками.

Подписанные APK и архивы предыдущих выпусков не изменялись: их имена, содержимое
и контрольные суммы остаются прежними. Выпуск APK с новым названием в интерфейсе
требует сборки из обновлённых исходников с исходными ключами подписи.
