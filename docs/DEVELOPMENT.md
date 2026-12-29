# Сборка и проверки

Все команды ниже выполняются из корня репозитория. Python 3.10+; для тестов LetWidgets — JDK 17+, для плагинов JetBrains — JDK 21+. Перед выпуском пройди [чек-лист релиза](RELEASING.md).

## Проверки перед PR

```sh
python3 scripts/check.py
python3 scripts/build-themes.py
python3 installers/let/tests/test_installer.py
python3 -m unittest discover -s apps/server/agent/tests
python3 apps/android/letwidgets/tests/run.py
python3 apps/android/letwidgets/tests/release_test.py
```

`check.py` проверяет синтаксис Python, JSON/XML, shell-скрипты, относительные ссылки документации, целостность архивов, контрольные суммы APK и наличие файлов, нужных Let. Команда ничего не устанавливает.

Тесты Let работают во временных каталогах и подменяют установку пакетов. Проверки Lua-конфига выполняются при наличии Hyprland; без него пропускаются. Тесты агента сервера проверяют разбор `/proc`, Docker API через подставной Unix-сокет, клиент Waybar, токен-аутентификацию, чтение токена из файла и запись `ssh.json`/`agent.token` без внешней сети. LetWidgets тестирует календарь, настройки, изоляцию кэша и переключение звука с подставными Android-компонентами, без устройства и сети.

Эти же команды запускает GitHub Actions на Python 3.10 и 3.14. В CI не устанавливаются дотсы, не запускаются desktop-приложения и не используется релизный ключ Android. Настоящие звуки/DND, Wayland и внешний вид проверяются на устройстве отдельно.

## Дотсы и Waybar

Отдельно от CI проверь обновление дотсов и поведение мини-окон. Нужны системные PyGObject, GTK 3 и gtk-layer-shell. Тесты, которым нужен дисплей, могут быть пропущены без графической сессии.

```sh
python3 dots/hyprland/tests/test_dots_update.py
python3 dots/hyprland/tests/test_material.py
python3 dots/hyprland/tests/test_notification_history.py
python3 dots/hyprland/tests/test_quick_settings.py
python3 dots/hyprland/tests/test_popups.py
python3 dots/hyprland/tests/test_wireless.py
```

Проверяй жесты и очистку уведомлений на тестовом экземпляре Mako, а не на личной истории. Проверка анимаций Waybar описана в [руководстве по виджетам](../AGENT.md).

## Темы

```sh
# Все семь тем
python3 scripts/build-themes.py

# Только нужная
python3 themes/clion/build.py
python3 themes/zen/build.py
```

Скрипты используют только стандартную библиотеку Python и пишут готовые файлы в `dist/` соответствующей темы. Коммить обновлённые установочные файлы вместе с исходниками; в описании PR укажи приложение и версию, на которой проверял оформление.

## Плагины JetBrains и расширения Firefox

```sh
# SDK установленной IDE 2026.2+, папка с lib и jbr
IDE_HOME=/path/to/CLion python3 apps/jetbrains/build.py
# ER-диаграмма, нужен SDK с Database Tools and SQL
IDE_HOME=/path/to/CLion python3 apps/jetbrains/build.py database-map
# Выборочная сборка плагинов, обновлённых в v3.1.0
IDE_HOME=/path/to/CLion python3 apps/jetbrains/build.py project-map git-galaxy port-manager build-monitor
# Проверить кодирование и отмену экспорта, нужны ffmpeg с libx264 и ffprobe
LET_TEST_VIDEO=1 IDE_HOME=/path/to/CLion python3 apps/jetbrains/build.py code-replay
# Пересобрать демо MP4 и PNG тем же рендерером, без IDE (JDK 21+)
bash apps/jetbrains/code-replay/demo/render.sh
# Два неподписанных тестовых архива Firefox
python3 apps/firefox/build.py
python3 apps/firefox/tests/smoke.py
```

[JetBrains](../apps/jetbrains/README.md): 15 из 17 плагинов собираются через `build.py` с локальными тестами, проверками XML, ZIP и генерацией SHA256SUMS. Docker Build и License Header используют Gradle (см. ниже). [Firefox](../apps/firefox/README.md): временная установка,
изолированный тестовый профиль, локальная HTML-страница вместо подключения к YouTube.
Плагины и расширения устанавливаются вручную, не через мастер дотсов.

## Android

```sh
python3 apps/android/letwidgets/build.py
# Если SDK уже скачан:
python3 apps/android/letwidgets/build.py --offline
```

Нужны Android Platform 35 и Build Tools 35.0.0; сборщик умеет скачать отсутствующие инструменты. Результат — APK, архив исходников и `SHA256SUMS` в `apps/android/letwidgets/dist/`.

Каталог `apps/android/letwidgets/signing/` содержит локальный ключ и пароль. Сборка на новом checkout создаёт собственный ключ: такой APK не обновит уже установленную версию с другой подписью. Для совместимого релиза нужен прежний ключ; его не нужно добавлять в Git или исходный ZIP. Старые сборки можно держать в `.local/archive/` или публиковать вручную в GitHub Releases.

## Плагин License Header

```sh
cd apps/jetbrains/license-header
JAVA_HOME=/usr/lib/jvm/java-21-openjdk ./gradlew build
JAVA_HOME=/usr/lib/jvm/java-21-openjdk ./gradlew buildPlugin
```

Нужен JDK 21; Gradle скачивается через wrapper. Тесты запускаются той же командой
`build`. Готовый архив — `build/distributions/license-header-1.0.0.zip`; его
устанавливают через **Settings → Plugins → Install Plugin from Disk**. Подробности
и описание пресетов: [apps/jetbrains/license-header](../apps/jetbrains/license-header/README.md).

## Плагин Docker Build

```sh
cd apps/jetbrains/docker-build
JAVA_HOME=/usr/lib/jvm/java-21-openjdk ./gradlew build
JAVA_HOME=/usr/lib/jvm/java-21-openjdk ./gradlew buildPlugin
```

Нужен JDK 21; Gradle скачивается через wrapper. Готовый архив —
`build/distributions/docker-build-1.3.0.zip`. Подробности:
[apps/jetbrains/docker-build](../apps/jetbrains/docker-build/README.md).

## Установщик

```sh
bash install.sh --dry-run
python3 let.py --plan installers/let/example-plan.json --dry-run
```

Код мастера и работы с файлами — в `installers/let/`. При изменении структуры обновляй пути в `core.py`, команды документации и тесты. Подробности установки и отката: [Let](../installers/let/README.md).
