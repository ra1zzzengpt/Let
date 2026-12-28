# Структура репозитория

```text
.
├── apps/
│   ├── android/letisland/    # Let Island: плавающая капсула для Android, APK и тесты
│   ├── android/letwidgets/   # LetWidgets: виджеты телефона, APK и инструменты Android SDK
│   ├── wear-os/watchfaces/   # Bubble Arcs для Wear OS
│   ├── jetbrains/            # Шестнадцать независимых плагинов IDE и общие модули
│   ├── firefox/              # WebExtensions YouTube и Startpage
│   └── server/agent/         # Серверный агент, Docker и JSON API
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
├── docs/                # Установка, разработка, выпуск и иллюстрации
├── changelog.md         # Изменения по версиям Let
├── .github/             # CI и шаблоны issues/PR
├── let.py               # CLI из корня
└── install.sh           # Основная точка входа
```

Начни с [обзора Let](../README.md), [каталога плагинов](../apps/jetbrains/README.md) или [инструкции для релиза](RELEASING.md). [Ручная установка](INSTALL.md). Темы держат исходники в `src/` или `chrome/`, а готовые установочные файлы — в `dist/`. LetWidgets использует обычную структуру `app/src/main/` для Android.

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
| `apps/docker-build/`, `apps/license-header/` | `apps/jetbrains/docker-build/`, `apps/jetbrains/license-header/` |
| `devwidgets/` | `apps/android/letwidgets/` |
| `homelet/` | `installers/let/` |

Основные команды — `bash install.sh` и `python3 let.py`. Старый `python3 homelet.py` остаётся совместимым входом. Пользовательские каталоги Let в XDG data/state, Android package ID, имена плагинов и папки CSS внутри браузерных профилей сохранены. Установленные через Let конфиги — отдельные копии, поэтому перемещение исходников их не затрагивает.

Если старая установка напрямую ссылалась на папку внутри этого checkout, потребуется переустановка через Let. Старый `dots/hyprland/uninstall.sh` оставлен для восстановления установок, сделанных прежним самостоятельным установщиком. Для Let используется `python3 let.py --restore`.

Для существующих локальных сборок с игнорируемыми каталогами `signing/` и `.toolchain/` перенеси их
из старой папки приложения в соответствующую новую **до** следующей сборки. Не перезаписывай
существующие ключи, не добавляй их в Git. Имя workflow `devwidgets-release.yml` и имена секретов
сохранены для непрерывности счётчика релизов и совместимости подписи.

## Ребрендинг в Let

Публичное название проекта, интерфейсы, документация, баннер README и названия
новых сборок используют Let. Мастер установки находится в `installers/let/`.
Технические пути `homelet` в XDG data/state, ID приложений и плагинов, имена
ресурсов, переменные `HOMELET_*`, маркеры управляемых настроек и alias ключа
подписи сохранены для совместимости с существующими установками.

Подписанные APK и архивы предыдущих выпусков не изменялись: их имена, содержимое
и контрольные суммы остаются прежними. Выпуск APK с новым названием в интерфейсе
требует сборки из обновлённых исходников с исходными ключами подписи.
