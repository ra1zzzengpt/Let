# Ручная установка

Скачай репозиторий целиком. Команды выполняй из его корня; для скриптов нужен Python 3.10+. Браузеры, IDE и Telegram должны быть установлены отдельно. Готовые файлы уже лежат в `dist/`, собирать их не нужно.

## Обновление с v3.0

- **Дотсы:** после публикации используй **Super+I → About → Check for updates** или из каталога v3.1.0 выполни `python3 dots/hyprland/apply-material.py --check`. Если нет конфликтов, повтори без `--check`. Сохрани напечатанный путь к резервной копии. [Откат обновления](../dots/hyprland/README.md#material-redesign-apply-review-and-restore) отличается от отката полной установки.
- **JetBrains:** в [каталоге плагинов](../apps/jetbrains/README.md) выбери ZIP и установи **без распаковки** через **Settings → Plugins → ⚙ → Install Plugin from Disk…**. Для обновления Project Map выбери ZIP 2.0.0. Он заменяет 1.0 и сохраняет режим Spiral. Для него, Git Galaxy, Port Manager и Build Monitor нужна IDE 2026.2+. Для [Let Database Map](../apps/jetbrains/database-map/README.md) включи Database Tools and SQL в CLion или RustRover 2026.2+. Port Manager требует Linux с `iproute2`; Git Galaxy — `git` в PATH.
- **Zen:** для исправлений ChatGPT повтори [установку темы](#firefox-и-zen) в нужном профиле и полностью перезапусти браузер. Переустанавливать Firefox не нужно.

Обновление дотсов не устанавливает пакеты, плагины или темы браузера. Все компоненты можно обновлять независимо.

## Дополнения и отдельные темы

- [Плагины JetBrains](../apps/jetbrains/README.md)
- [Расширения Firefox](../apps/firefox/README.md)
- [Discord](../themes/discord/README.md) и [Spotify](../themes/spotify/README.md)
- [Циферблаты Wear OS](../apps/wear-os/watchfaces/README.md)

## Firefox и Zen

1. В нужном браузере открой `about:support` → **Папка профиля → Открыть папку**, скопируй путь.
2. В `about:config` выставь `toolkit.legacyUserProfileCustomizations.stylesheets` → `true`, полностью закрой браузер.
3. Запусти команду для своего браузера, подставив его профиль:

   ```sh
   python3 themes/firefox/install.py "/путь/к/профилю/Firefox"
   python3 themes/zen/install.py "/путь/к/профилю/Zen"
   ```

4. Запусти браузер, включи тёмную тему: Firefox — **Дополнения и темы → Темы → Тёмная**, Zen — в настройках внешнего вида.

Стили Google, GitHub, YouTube и ChatGPT установятся вместе с темой. На этих сайтах тоже включи тёмное оформление.

## CLion и RustRover

В **Settings → Plugins → ⚙ → Install Plugin from Disk…** выбери ZIP для своей IDE и перезапусти её:

| IDE | ZIP | Название темы |
| --- | --- | --- |
| CLion | [Monochrome-Dark.zip](../themes/clion/dist/Monochrome-Dark.zip) | Monochrome Dark |
| RustRover | [Monochrome-Dark-RustRover.zip](../themes/rustrover/dist/Monochrome-Dark-RustRover.zip) | Monochrome Dark RustRover |

В Settings выбери это название в **Appearance & Behavior → Appearance → Theme** и **Editor → Color Scheme**. Нужна IDE со встроенной Islands Dark.

Если нужна только схема редактора: **Editor → Color Scheme → ⚙ → Import Scheme → IntelliJ IDEA color scheme (.icls)** → [CLion](../themes/clion/dist/Monochrome-Dark.icls) или [RustRover](../themes/rustrover/dist/Monochrome-Dark-RustRover.icls) → выбери импортированную схему → **Apply**.

## Telegram

Отправь файл себе в **Избранное**, открой внутри нужного клиента → **Применить**:

- **Desktop:** [Monochrome-Dark.tdesktop-theme](../themes/telegram/dist/Monochrome-Dark.tdesktop-theme).
- **Android:** [Monochrome-Dark.attheme](../themes/telegram/dist/Monochrome-Dark.attheme).

## LetWidgets — Android 8+

**Переход с 4.x:** у 5.0 новый ключ подписи. Сначала экспортируй фото в ZIP за пределы приложения и запиши настройки. Затем удали прежнюю основную версию. Потребуется заново добавить виджеты, указать настройки и импортировать фото. Отдельную 4.9 Preview удалять не нужно.

Установи на телефон [LetWidgets-5.0-standalone.apk](../apps/android/letwidgets/dist/LetWidgets-5.0-standalone.apk), разрешив установку из этого источника, если Android попросит. Открой приложение → **GitHub and server settings** → укажи ник GitHub, адрес сервера и порт → **Save and refresh**. Добавь виджеты через **Виджеты → LetWidgets**. Для Code / Life нажми **Allow Do Not Disturb access** и выдай разрешение.

## Hyprland, Waybar, Kitty, Fuzzel, Mako

Для Arch Linux; нужен Hyprland с Lua API (конфиг проверен на 0.56.2). Установи зависимости:

```sh
sudo pacman -Syu --needed fastfetch pacman-contrib hyprland waybar fuzzel kitty mako hyprlock hypridle \
  grim slurp satty wf-recorder ffmpeg gst-plugin-gtk gst-libav gst-plugins-base gst-plugins-good gst-python wl-clipboard cliphist brightnessctl wireplumber pipewire \
  tesseract tesseract-data-eng tesseract-data-rus \
  pipewire-pulse libpulse xdg-desktop-portal xdg-desktop-portal-hyprland \
  hyprpolkitagent ttf-jetbrains-mono ttf-nerd-fonts-symbols-mono playerctl \
  noto-fonts cava libnotify networkmanager iproute2 bluez bluez-utils upower power-profiles-daemon \
  python python-gobject python-cairo python-pillow gtk3 gtksourceview4 md4c gtk-layer-shell gcc pkgconf json-glib
```

Последние три пакета нужны для локальной сборки [анимаций Waybar](../dots/hyprland/README.md#waybar-hover-and-click-feedback). Простое копирование конфигов не собирает CFFI-модуль. Для автоматической сборки используй [установщик Let](../installers/let/README.md).

Сохрани прежние каталоги `hypr`, `waybar`, `kitty`, `fuzzel`, `mako` из `${XDG_CONFIG_HOME:-$HOME/.config}` в резервную копию и убери их с прежнего места, затем скопируй конфиги:

```sh
mkdir -p "${XDG_CONFIG_HOME:-$HOME/.config}"
cp -a dots/hyprland/config/{hypr,waybar,kitty,fuzzel,mako} "${XDG_CONFIG_HOME:-$HOME/.config}/"
```

В скопированном `waybar/` создай из `*.example.json` файлы без `.example` и впиши свои GitHub, сервер, погоду и приложения. В `hypr/config/keybinds.lua` замени `zen-browser` и `nautilus` на свои программы; монитор при необходимости настрой по `hypr/host.example.lua` в `hypr/host.lua`. Для Wi-Fi/Bluetooth нужны работающие NetworkManager/bluetooth. Проверь конфиг и заново войди в Hyprland:

```sh
hyprland --verify-config -c "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/hyprland.lua"
```

### Агент сервера для виджета SSH

Сам по себе виджет проверяет только TCP/SSH-banner. Чтобы видеть CPU, RAM, диски
и Docker-контейнеры, задеплой на сервере агент из
[`apps/server/agent`](../apps/server/agent/README.md). Образ собирается на основном
ПК и публикуется в registry:

```sh
cd apps/server/agent
docker build -t ghcr.io/ВАШ_ЛОГИН/homelet-agent:latest .
docker push ghcr.io/ВАШ_ЛОГИН/homelet-agent:latest
```

На сервере:

```sh
cd apps/server/agent
cp .env.example .env
# В .env: AGENT_IMAGE=ghcr.io/ВАШ_ЛОГИН/homelet-agent:latest
#         AGENT_TOKEN=... (например, openssl rand -hex 32)
chmod 600 .env
docker compose pull && docker compose up -d
```

Агент слушает порт `AGENT_PORT` (по умолчанию `8787`) и публикует его на хосте.
Используй адрес в доверенной локальной сети или VPN, например
`http://IP-СЕРВЕРА:8787`. Не открывай HTTP-порт агента в интернет. Затем на ноутбуке:

```sh
python3 ~/.config/waybar/server_status.py --pair http://server.example.org:8787
```

Команда спросит токен (ввод скрыт), проверит агент и запишет
`~/.config/waybar/ssh.json` и `~/.config/waybar/agent.token` с правами `600`.
`agent_url` — это адрес HTTP-агента, а не SSH; `host` и `port` в `ssh.json`
остаются для резервной проверки SSH. Вручную можно указать `token`,
`token_file`, `token_command` или переменную `HOMELET_AGENT_TOKEN`.

Агент отдаёт данные по HTTP с токеном; для доступа из интернета используй
приватную сеть или reverse proxy с HTTPS. Если `agent_url` не указан, виджет
продолжит работать как раньше — только проверка SSH. Подробности, переменные и
ограничения: [apps/server/agent/README.md](../apps/server/agent/README.md).

## SDDM — тема экрана входа

Для уже используемого SDDM:

```sh
sudo pacman -Syu --needed sddm qt6-declarative qt6-svg
sudo bash dots/hyprland/install-sddm.sh
```

Тема появится при следующем открытии экрана входа.
