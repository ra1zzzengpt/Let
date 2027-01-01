# Let Material · Hyprland

Install with [Let](../../installers/let/README.md) from the repository root: `bash install.sh`. The quick installer shows a desktop plan and asks for one confirmation. Configure GitHub, server, weather and applications afterward with **Super+I**.

The default Waybar layout has System, Settings, workspaces, Dev and media on the left,
date, time, weather and metrics in the center, and tray icons and device controls on
the right. Change the order in **Super+I → Waybar**. The desktop uses Hyprland's Lua API.

**[New in v3.1.0](../../changelog.md#v310)** · [Panel controls](#panel-popups) · [Notifications](#notification-center) · [Hover and animations](#waybar-hover-and-click-feedback) · [Shortcuts](#keys) · [Settings](#let-settings)

## Material redesign: apply, review and restore

Оформление Waybar, мини-окон, Fuzzel, Mako, Kitty, Hyprlock и SDDM основано на
[Material 3](https://m3.material.io/styles/shape/overview-principles) и вдохновлено
[end-4](https://github.com/end-4/dots-hyprland). В **Settings → Appearance** можно
выбрать одну из 12 палитр и настроить оформление обоев.

Для уже установленной версии:

```sh
python3 dots/hyprland/apply-material.py --check
python3 dots/hyprland/apply-material.py
# Только если нужно обновить и тему экрана входа:
sudo bash dots/hyprland/install-sddm.sh
```

Обновление сохраняет ссылки Let и персональные JSON, токен сервера,
`host.lua`, масштаб экрана, хоткеи, порядок модулей и обработчики кнопок.
Неизвестные ручные правки в заменяемых файлах останавливают применение
до записи. Waybar, Mako, Hyprland и открытые Kitty перечитывают конфиги;
уже работающий экран блокировки обновится при следующем запуске Hyprlock.
SDDM меняется при следующем входе, служба и текущая сессия не перезапускаются.

Резервная копия пользовательских файлов выводится после применения:

```sh
python3 dots/hyprland/apply-material.py --restore /path/printed/after/apply
```

Она хранится в `~/.local/state/homelet/material-backups/` (с учётом XDG_STATE_HOME).
Каждое применение — отдельный шаг: для полного отката нескольких обновлений
восстанавливай копии от новой к старой. Новые ручные изменения блокируют
автоматический откат. Копия прежней
темы SDDM и её конфигурации — в `/var/lib/homelet/sddm-backups/`; путь выводит
системный установщик. Для отката SDDM восстанови `theme/` в
`/usr/share/sddm/themes/minimal-hyprland/` и сохранённый конфиг в `/etc/sddm.conf.d/`.

Оригинальные фигуры генерирует `tools/material_assets.py` (нужен `rsvg-convert`).
Готовые PNG/SVG включены в конфиги, поэтому для установки генератор не нужен.
Статический фон отображает один GTK layer-shell процесс из
`config/hypr/material/wallpaper.py`: без постоянного таймера перерисовки, с поддержкой
подключения мониторов и защитой от повторного запуска. SIG HUP перечитывает фон.
Общие цвета панели и popup-окон находятся в `waybar/style.css` и `waybar/popups.css`.
В отдельной теме SDDM оформление задаёт `Main.qml`.

```sh
python3 dots/hyprland/tests/test_material.py
python3 installers/let/tests/test_installer.py
python3 scripts/check.py
fuzzel --check-config --config dots/hyprland/config/fuzzel/fuzzel.ini
```

Проверены сохранность персональных настроек и ссылок, повторное применение,
откат и защита новых правок; порядок модулей и действия кнопок не изменены.
Hyprlock отрисован в отдельной вложенной сессии, SDDM — через `--test-mode`.
Проверка внешнего вида не заменяет реальный вход с паролем после выхода из сессии.

## Components and requirements

Arch Linux or an Arch derivative with pacman, Bash, Git and a working Hyprland
session. Components: Waybar, Fuzzel, Kitty, Mako, Hyprlock, Hypridle, Grim, Slurp,
wl-clipboard, brightnessctl, PipeWire/WirePlumber, playerctl, libnotify and
JetBrains Mono. The network and Bluetooth buttons open GTK panels on the
corresponding monitor. See the [package list](../../docs/INSTALL.md#hyprland-waybar-kitty-fuzzel-mako) for a manual setup. No GNOME settings window or extra
applet runs in the background. NetworkManager, BlueZ, portals and the existing
power manager remain system responsibilities. Hyprpolkitagent supplies prompts.
Wi-Fi supports saved profiles and personal/open networks; passwords go through
masked input and stdin. New enterprise/hidden networks need a profile configured
separately. Bluetooth supports scanning, connect/disconnect and pairing devices
that do not require PIN entry or numeric confirmation. For those pairing flows,
use an interactive `bluetoothctl` agent once; subsequent connections use the menu.
Esc closes a menu without changing a connection. Scans run only on request.
Let lets you select Zen or Firefox and a file manager for the bindings.

## Installation and recovery

From the repository root:

```sh
bash install.sh
# Inspect the quick plan without applying it:
bash install.sh --dry-run
# Undo a Let installation:
python3 let.py --restore
```

The default plan installs dots. Use `--advanced` for optional components. Existing user configs are backed up;
new links point into a personal release under XDG data, independently of this
checkout. The wrapper `dots/hyprland/install.sh` uses the same quick flow, limited to dots.
SDDM is optional; its theme does not enable a display manager.
See the [installer guide](../../installers/let/README.md) for packages,
profiles, backups and the limits of rollback.

`uninstall.sh` in this folder is only for recovering older installations made
by the former standalone installer. It uses their saved manifest under
`~/.local/state/minimal-hyprland`; it is not the Let uninstaller.

## Keys

| Binding | Action |
| --- | --- |
| Super+T / D | Kitty / Let application search |
| Super+C | Clipboard history, images and pins |
| Super+F / E | Existing browser / file manager |
| Super+Q | Close window |
| Super+arrows | Focus |
| Super+Ctrl+arrows | Move window |
| Super+Shift+arrows | Resize window |
| Super+Ctrl+F / Super+Shift+F | Fullscreen (panel hidden) / maximize (panel stays) |
| Super+Alt+F | Toggle floating |
| Super+Tab | Overview of all ten spaces |
| Super+V | Toggle full-screen Let Vibe with 2.5D speakers and synced lyrics |
| Super+Z | Toggle the DeepSeek Flash chat drawer |
| Super+X | Toggle the translator |
| Super+M | Toggle the [interactive map](#maps) |
| Super+1…0 / Super+Shift+1…0 | Workspace / move window within the current space |
| Super+Ctrl+1…0 / Super+Ctrl+Shift+1…0 | Switch space / move window to another space |
| Super+Ctrl+wheel | Previous / next space |
| Super+left/right mouse drag | Move / resize |
| Super+Space | Switch US/Russian keyboard layout |
| Super+L / power key | Lock |
| Super+R | Reload configuration |
| Super+W | Local wallpaper gallery |
| Super+Shift+S | Select a region in Let Screenshot Studio |
| Print / Super+Print | Region / all displays to clipboard |
| Shift+Print / Super+Shift+Print | Region / all displays in Satty editor |
| Super+Shift+R | Record the focused display; press again to stop and open Let Clips |
| Ctrl+Print / Super+Ctrl+Print | Record a region / the focused display; press again to stop and edit |
| Ctrl+Shift+Print | Let Clips: open a video or record with optional system sound |
| Audio, microphone, brightness and media keys | Native controls |

Three-finger horizontal swipes stop at the edges of the current space. The former Super+Space media
binding conflicted with layout switching and is omitted. Serpantinum widgets
are replaced with the Let controls.

### Let tool shortcuts

**Super+I → Shortcuts**: choose a Let tool in the new or edited shortcut form, set modifiers and an XKB key, then save. **Custom command or application** still accepts arbitrary commands. The presets are UI choices only: Let writes an ordinary command into the existing shortcut store, with no environment variables or aliases added. Stock compositor actions keep their original dispatcher.

### Wireless batteries

**Settings → Waybar → Wireless batteries** shows the lowest reported peripheral percentage; hover for individual BlueZ and kernel device batteries. The module polls every 30 seconds and disappears when nothing is available. Without a G435 receiver, clicking opens Bluetooth. Low charge (15% or less) uses the warning color. The background marks connected Bluetooth headphones or a successful G435 reading, not other peripherals or the USB receiver alone. For G435 this reflects the last safe sample, not a live link check.

**Logitech G435 LIGHTSPEED.** Click the battery module with the USB receiver plugged in to open a panel centered on the clicked monitor. The left column shows the receiver, output status and audio format. The 3D headset sits inside a battery ring in the middle, with Sound on the right. The model and ring follow the active shell palette. Narrow displays use tabs. Drag the headset to rotate it, scroll to zoom or double-click to reset. With the model focused, use the arrow keys, **+**/**−** and **Home**. The view renders on demand with OpenGL 3.3 and falls back to a still image when unavailable. The battery ring reads the shared cache only. Hover for the estimate time or the reason a reading is missing. Close with **Esc**, **×** or another click on the module.

The mixer controls the **current default output** and individual playback streams, just like Sound. **Use G435** switches to the detected USB output and respects the **Move playing apps** checkbox. Opening the panel doesn't change the output. The mixer and model work without the battery helper.

**Battery estimate.** For the USB receiver (`046d:0acb`; `0adf` is experimental upstream), review and install the optional [g435-tray](https://github.com/deddroid/logitech-g435-battery) package:

```sh
yay -S logitech-g435-battery-bin
```

Unplug and reinsert the receiver to load the included udev permissions. No standalone tray process is needed. Let invokes `g435-tray --once` only when the headset's playback **and** capture streams are closed. The receiver can briefly interrupt audio when queried. The result is a voltage estimate, less accurate while charging. A session cache shared by monitors lasts 15 minutes; failures retry after two minutes. A dash means unavailable, not 0%. Hover for the reason or sample time. Apps holding a stream open can defer updates indefinitely.

## Editing and displays

`config/hypr/hyprland.lua` contains startup and monitor defaults;
`config/hypr/config/` contains settings and bindings. Other component folders
hold their normal native configuration files. Edit the installed files in
`~/.config/` for local tweaks; edit this checkout when developing shared defaults.

`config/hypr/host.lua` is ignored by Git and holds local monitor overrides.
Let can generate it; `config/hypr/host.example.lua` documents the format.
Without an override, displays use their preferred mode, automatic placement
and scale 1. Use `hyprctl monitors` to determine names and modes.
The panel height is 40 logical pixels, with a 6-pixel top margin; it follows
compositor scaling. The visual updater keeps the existing monitor scale.
Windows use 18-pixel corners, 2-pixel borders, 8-pixel outer gaps and 4-pixel
inner gaps. Blur stays off; shadows and short transitions provide depth.

Validate changes with:

```sh
hyprland --verify-config -c "$PWD/config/hypr/hyprland.lua"
hyprctl configerrors
```

## Laptop behavior

Touchpad tapping and natural scrolling are enabled; two-finger scrolling uses
libinput's default. Adjust these under **Settings → Keyboard & touchpad**.
Animation preferences are under **Sounds & motion**. Brightness is bounded above zero. Waybar reads CPU/RAM every
10 seconds and battery every 60 seconds; battery transitions at 20% and 10%
produce notifications without another daemon.

Hypridle locks after five minutes and before system sleep. It does not schedule
suspend or handle the lid; systemd-logind and the existing power manager keep
those policies. Avoid running a second idle/lock manager. The old configuration
started Serpantinum, clipboard history watchers and Easyeffects; the new one
does not. Existing services are not disabled by the installer.

After installation, manually check brightness, audio, tap/scroll/swipe, lock and
unlock, Wi-Fi/Bluetooth, battery notifications and external displays. Check lid
sleep and resume only when you are ready to suspend the laptop.

## Validation

Run `python3 installers/let/tests/test_installer.py` from the repository
root to exercise temporary installs and rollback. With Hyprland installed,
these tests also validate generated Lua configs. Hardware controls, Wayland
interaction and sleep/resume need a check in a real desktop session.

### Weather

Waybar shows the configured location’s temperature using [Open-Meteo](https://open-meteo.com/).
Hover for apparent temperature, wind and the data timestamp. Waybar runs `weather.py --watch` and
refreshes every 30 minutes. Requests use a 10-second timeout and need no API key.
If the network isn't ready at login, the panel shows `—°` and retries after
5, 10, 20 and 40 seconds, then once a minute until it gets a reading. Desktop
and lock-screen weather use the same retry schedule.

Set the city and coordinates under **Super+I → Weather**, then enable **Weather**
under **Waybar → Date & weather**. Coordinates are sent to Open-Meteo. Let keeps
both the local `waybar/weather.json` and the panel visibility choice on reinstall.

### Panel popups

The date opens the calendar; the time opens the clock, timer, stopwatch and
[Focus](#analog-clock-timer-stopwatch-and-focus). Click the weather for the
forecast. The volume icon opens audio controls; right-click toggles mute.
The brightness slider and Dim/Normal/Bright presets apply live through
`brightnessctl`. Clicking the language badge cycles the configured layouts.

The **power** button opens System with quick settings, notifications and
power actions. Reboot and shutdown require confirmation. The **bell** opens
[Notification Center](#notification-center). Use the separate **Let** logo
or **Super+I** for Settings. The GitHub module opens the [dashboard](#app-activity-and-github-dashboards)
when configured in Settings.

The GTK 3 / gtk-layer-shell mini-apps open without a redundant title or emblem.
Close a window with **Esc**, the full-size **×** at the upper right, or its
Waybar button. The smaller **×** on a notification dismisses just that card.
No popup process stays running after its window closes. The system tray is
part of the default right-hand group; hide it in **Settings → Waybar**.

Small Nerd Font symbols identify the right-hand indicators; hover
for English labels. The panel uses Google Sans when installed, with Noto Sans as a fallback.
Kitty keeps JetBrains Mono and gains a coordinated, readable ANSI palette. Let includes Symbols Nerd Font Mono among the dependencies.
An existing Iosevka Nerd Font can also supply the icons. Icons add no background processes.

### Maps

Press **Super+M** to toggle the centered map on the pointer’s monitor. Search for
an address, landmark or `latitude, longitude` with **Enter**. **Ctrl+F** focuses
search. Drag to pan, scroll over a point to zoom, or use the arrow and **+/−**
keys with the map focused. Switch between **Let** and **Original** colors, use
**World** to zoom out and **Esc** to close.

Click to drop a pin. **Address** looks up the nearest address. Choose **From here**,
then click or search for a destination and select **Drive here** to see a driving
route, distance and estimated time. **Clear** removes pins and results.

No API key or location permission is needed. Visible tiles come from
[© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) and up to
1,024 are cached under `$XDG_CACHE_HOME/homelet/maps` (default `~/.cache/homelet/maps`).
Only submitted text searches and explicit address lookups go to
[Nominatim](https://nominatim.openstreetmap.org/); decimal coordinates are parsed
locally. **Drive here** sends both endpoints to [OSRM](https://project-osrm.org/).
These public services can rate-limit requests. Let does not save queries or routes.

### Material motion

Windows ease in from 86% size and ease out to 92%; movement uses short eased
transitions. A new workspace slides in over the background, while the previous
workspace is removed immediately so its windows never linger over the next one.
Menus and notifications animate on entry, and panel buttons smoothly change
hover colours.
The active workspace flower rotates into place over 420 ms, with its number
remaining upright. This one-shot panel animation is defined in `waybar/style.css`.
With **Waybar → Application icons**, switching windows or workspaces turns
each active workspace icon 360° around its own center in 420 ms. The icons
ease into motion and settle upright without moving the label. The
pre-rotated icon glyphs live in `waybar/workspace-turn.ttf` (derived from Nerd
Fonts Symbols, see `waybar/WORKSPACE-TURN-LICENSE.txt`) and are selected by
`waybar/workspaces.py`. The updater restarts the stock Waybar process when
this font changes. If you launch Waybar with custom arguments, fully restart
it after updating: reloading CSS alone leaves the old font map in memory.
Set `fastAnimations` to `false` at the top of `config/hypr/config/settings.lua`
to disable compositor animations.

### Local wallpapers

Press **Super+W** to toggle the compact wallpaper widget at the bottom of the
screen. Use **Left/Right** to browse, **Enter** to apply, and **Esc** to close.
The central card is selected; click a neighboring card to move to it. It initially reads `~/Pictures/Wallpapers`;
use **Add folder** for other directories, **Refresh** after adding images, and
the folder selector to narrow the gallery. Search matches filenames and
**Favorites** shows starred images. Use **↶ 90°** / **↷ 90°** or **Ctrl+Left/Right**
to rotate the selected preview. **Apply** saves that image's orientation even
when you switch wallpapers or change colors. **Esc** discards unapplied turns.
The original file is never edited. Supported formats: JPEG, PNG, WebP and BMP. Each added
folder is scanned directly; add subfolders separately if needed.

**Shuffle** is off by default. Choose **On startup** to pick a new image each
time the wallpaper renderer starts, or an interval from **Every minute** to
**Every day** to start a timer. The first timed change happens after one full
interval, even if you close the picker. Shuffle uses all added folders, not the
current search or favorites filter. It skips the current image, the bundled
fallback and unreadable files. If nothing else is available the image stays in
place. Video wallpapers pause shuffle.

**Transition** defaults to **Random**: each change uses a crossfade, zoom,
diagonal wipe or expanding circle across all monitors. Pick a specific effect
or **Off** to disable transitions. Turning off system animations also disables
these transitions. Both menus save immediately without pressing **Apply**.

Folders, favorites and the selected image are stored in
`~/.local/state/homelet/wallpaper/` (or `$XDG_STATE_HOME/homelet/wallpaper/`).
The applied image is saved as an independent copy, survives login and remains
available if the original is moved. The renderer requests animation frames
only during the 550 ms transition.
The wallpaper applies to all desktop monitors. Lockscreen and SDDM retain their
bundled background, and the monochrome panel palette is preserved.

### Analog clock, timer, stopwatch and Focus

Click the date for the calendar, or the time for a palette-matched analog clock
with local time and date. Switch to **Timer** or **Stopwatch** above the dial. Set
minutes/seconds and Start a timer; Cancel / reset cancels it. The stopwatch
supports Start, Pause and Reset. Both retain their state when the popup closes.
The display updates once per second only while open. No Python process stays
running for the clock when its popup is closed.

Select **Focus** in the clock to start a Pomodoro. Choose work / break minutes
(**15 / 3**, **25 / 5**, **50 / 10**). During work, Mako silences popups via
`let-focus`. A completed session adds to today's count and focused minutes
for this login, releases only that mode and starts a break automatically.
**End session** cancels without credit; **Skip break** ends a break early.
Start the next session manually. Reopening the clock during either phase returns
to Focus. Closing the popup does not stop the countdown. Both phases count sleep
and use user systemd timers. Manual Do Not Disturb remains independent and can
also silence the completion alerts.

Timer delivery uses a transient user systemd timer and notify-send. At expiry,
a rounded Mako notification appears at the top right for 10 seconds.
Timers count real elapsed time and do not wake the laptop; a deadline passed
during sleep is delivered after resume. Stopwatch elapsed time includes sleep.
Clock state is session-local in `$XDG_RUNTIME_DIR/minimal-hyprland`; restarting
the laptop clears it. General notifications use the same corner and last five
seconds by default. Reload changes with `makoctl reload` and restart Waybar.

### Clipboard history

Super+C opens a searchable Fuzzel menu of the last 200 copied text entries.
Select an entry to copy it back, then paste normally with Ctrl+V (or the
application's paste shortcut). Esc leaves the clipboard unchanged.
Cliphist and wl-paste capture text only; images are not stored. A single watcher
starts with Hyprland. For an existing session, start it once with:

```sh
nohup bash ~/.config/hypr/clipboard.sh watch >/tmp/minimal-clipboard.log 2>&1 &
```

History starts when this watcher starts. It is kept in
`${XDG_CACHE_HOME:-~/.cache}/minimal-hyprland/clipboard.db`, outside Git; old
cliphist databases remain untouched. Cliphist skips clipboard content marked
sensitive by supporting applications; ordinary copied text is retained locally.

### Let Clips · screen recording and video editor

**Ctrl+Print** selects a region within a single display. **Super+Shift+R** or **Super+Ctrl+Print**
records the focused display. Press a recording shortcut again or click **● REC** in
Waybar to stop and open the editor. Esc during selection cancels capture.
These shortcuts record without sound. **Ctrl+Shift+Print** opens Let Clips:
choose an existing local video or enable **Include system sound** before
recording. This records the default audio output, not the microphone.

- **Space** plays/pauses. Scrub the timeline and press **I** / **O** to set start
  and end. Drag on the preview to crop the frame. **Reset edits** restores the
  whole clip. **Mute** removes audio from the MP4 export.
- **Save MP4** exports H.264 with optional AAC; **Save GIF** creates a silent
  looping animation at 12 fps, up to 720 px wide. **Enter** or **Save & copy**
  exports MP4 and copies its file URI for pasting into file managers.
- The original MKV is kept in `Videos/Recordings` even if you close the editor
  with **Esc**. Exports go to `Videos/Clips` without replacing the source.
  Both folders follow the XDG Videos directory. Delete unwanted originals manually.

New installs include the dependencies. For an existing Arch installation, install
missing packages before applying the desktop update from the repository root:

```sh
sudo pacman -S --needed wf-recorder ffmpeg gst-plugin-gtk gst-libav gst-plugins-base gst-plugins-good gst-python
python3 dots/hyprland/apply-material.py --check
python3 dots/hyprland/apply-material.py
```

### Screenshots and workspace buttons

**Super+Shift+S** selects a region with Slurp and opens Let Screenshot Studio.
Use Pen, Marker, Arrow, Box, Oval or Text to annotate. Drag Blur or Pixel over
an area; use **Cover** for sensitive data, since blur and pixelation are not
secure redaction. Crop keeps the dragged region. Frame adds a rounded outline,
shadow and gradient in the current palette. The slider changes stroke size or
filter strength. Undo with Ctrl+Z, redo with Ctrl+Shift+Z or Ctrl+Y.

Enter or Ctrl+C copies the flattened PNG and closes Studio. Ctrl+S writes a
new PNG to the XDG Pictures/Screenshots folder and keeps editing. Esc cancels
an active gesture or closes without exporting. Captures stay in memory until
export. On older installs, install `python-pillow` before applying this update.

Shift+Print selects a region and opens Satty for cropping, arrows, text and other
annotations. Super+Shift+Print edits a capture of all outputs. Enter copies the
edited image; Save writes to your Pictures/Screenshots folder; Esc exits without
saving. Plain Print and Super+Print still copy screenshots directly. Satty runs
only while editing. Temporary captures are removed when it exits.

### Spaces and workspaces

There are ten spaces, each with ten local desktops. **Super+Ctrl+2** switches
from desktop 3 in space 1 to desktop 3 in space 2 (Hyprland ID 13). **Super+1**
now selects desktop 1 in space 2 (ID 11). **Super+Ctrl+1** returns to the first
space. Use **0** for the tenth space or desktop. Hold **Shift** as well to take
the focused window with you. Scroll the space indicator to change spaces.

Waybar follows the focused workspace. Each Dock shows only windows from its
monitor's current space; its optional workspace filter narrows that to one
desktop. Other monitors keep their own visible desktops. This groups windows
inside one Hyprland session, not separate logins: pinned windows, single-instance
apps, files, clipboard, notifications and background processes remain shared.

The layers chip shows the current space. Buttons 1–9 and 0 show its desktops.
Number mode marks the active desktop with an eight-petal shape. Icon and mixed
modes use a tinted capsule with a thin outline, even on an empty desktop.
Waybar 0.15's built-in workspace buttons send legacy commands, so this configuration
uses custom buttons updated by a small event listener on the Hyprland IPC
socket. Status files live in XDG_RUNTIME_DIR; the listener re-sends the module
signal every few seconds so a missed update or a Waybar restart cannot leave a
pill stale.

### Workspace overview

Press **Super+Tab**, right-click a Waybar workspace, or open **Let Settings →
Waybar → Workspace overview**. The first screen shows all ten spaces with a
miniature map of each space's desktops. Click a space or press **1–9 / 0** to
switch spaces while keeping the local desktop number. Right-click a space to
inspect its workspaces without switching, or press **Workspaces** for the current
space. **← All spaces** or **Backspace** returns to the space overview.

Inside a space, each card shows window geometry and app classes at opening time,
not screenshots or window titles. Monitor labels identify visible desktops.

- Click a card or press **1–9 / 0** (10) to switch. Use the number field and
  **Go** for a desktop within the selected space. **Esc** dismisses the overview.
- To send the focused window without following it, enable **Move window** and
  choose a destination, or press **Shift+1…0** in the overview.
- Right-click a card to edit its name, or select a number below the cards.
  **Save name** pins the label in the overview even when the desktop is empty;
  save a blank name to reset it. Names appear in Waybar tooltips and are saved
  in `$XDG_STATE_HOME/homelet/workspace-names.json` (default `~/.local/state`).
  These are local labels, so numeric shortcuts and Dev session rules still work.

### Server status (SSH and agent)

The right-hand `SSH` module reads `config/waybar/ssh.json` (ignored by Git).
With only `host` and `port`, it keeps the original behavior: one TCP connection,
an SSH banner check and the same details in the popup. No login is attempted.

For CPU, RAM, disks, network, temperature and Docker containers, deploy
[`apps/server/agent`](../../apps/server/agent/README.md) on the server. Then pair
the widget from the laptop:

```sh
python3 ~/.config/waybar/server_status.py --pair http://server.example.org:8787
```

It asks for the token, verifies the agent and writes `ssh.json` plus a private
`agent.token` (mode `600`). `agent_url` is the HTTP agent address, not SSH;
`host` and `port` remain for the fallback banner check. Inline `token`,
`token_file`, `token_command` and `HOMELET_AGENT_TOKEN` are also supported. The
panel then shows CPU, memory and the running-container count. Click it for a detailed
popup with per-core load, memory/swap, filesystems, interface rates and the
container list. The popup can refresh on demand and lists running, paused and
stopped containers with image, status, health and Compose project/service.

The agent is polled once per 15-second Waybar interval over authenticated HTTP.
Data is collected by the agent every three seconds. When the agent is
unreachable the widget keeps the last good numbers and dims instead of
switching to a plain label, so the icon summary is never replaced by text; the
last response is cached in `~/.local/state/homelet/server-status.json` and the
popup falls back to the SSH banner check (`fallback` in `ssh.json` disables
that). Before the first successful poll there is nothing to show, so the module
stays hidden rather than printing `SSH ?`. The agent never logs in over SSH and
does not change the server. `agent_url` accepts HTTP or HTTPS; set `verify_tls`
to `false` only for a self-signed certificate on a trusted network.

### Notification Center

Click the **Waybar bell** for the right-hand Notification Center on that monitor.
Search app names, titles and message text, collapse an app group or switch to
**Active only**. In both System and the Notification Center, swipe a card
left or right (drag or two-finger scroll), or click **×**. Short drags snap
back. Active items offer **Open** when an app exposes a default action.
**Clear all** removes active and recent entries in both panels, including
those beyond the 30-row display limit. It becomes **Clear active** in the
active filter and hides while searching. Later arrivals are not cleared.
Mako does not support deleting individual history entries: Let stores only
hidden IDs and D-Bus session/daemon identifiers under `$XDG_RUNTIME_DIR` until Mako
restarts. The original history remains available to `makoctl history`.

**Right-click** the bell or use the **Do not disturb** tile to toggle Mako's
`do-not-disturb` mode. A crossed-out bell indicates manual DND or Focus. The
hover text distinguishes them. Both hide all priorities including timers and
battery warnings, without changing application audio or removing history.
Unexpired notifications may appear again when silence ends. Waybar checks
Mako every 10 seconds and displays `?` if unavailable.

For an existing Let installation, update the panel, clock and Mako together
from the repository root. The full desktop updater backs up changed files,
keeps custom bell handlers and preserves the configured history limit.

```sh
python3 dots/hyprland/apply-material.py --check
python3 dots/hyprland/apply-material.py
```

### One-click development session

A small `</>` button sits immediately to the right of workspace numbers. Click it
to open or arrange this layout (these are workspaces, not physical monitors):

| Workspace | Applications |
| --- | --- |
| 1 | CLion |
| 2 | RustRover |
| 3 | Zen Browser and Telegram |
| 4 | Kitty and WezTerm |

The launcher only arranges windows in the space selected at launch. Slots 1–10
are relative to that space. Legacy destinations 11–99 are absolute and only run
inside the corresponding space. Pinned windows are not moved.
The script launches an app only when no matching window is present. It does not
close windows, tabs or projects. A runtime lock ignores additional clicks while
startup is in progress. Moves use `follow = false`; new processes use a silent
workspace rule and `no_initial_focus` to avoid switching through workspaces.

A temporary startup check also matches newly appearing windows by class, since
Toolbox launchers and already-running single-instance applications may not inherit
a process-based rule. It checks for up to 90 seconds, ending once all launched
apps have appeared and window creation has settled for five seconds. Each window
is placed once, so a subsequent manual move is respected. No watcher remains
running afterward. Missing programs or windows produce a notification and stderr
message; other available applications still start.

CLion/RustRover are discovered from PATH or standard JetBrains Toolbox scripts
and application directories. Let writes the chosen apps and workspaces to
`session.json`; see `session.example.json` for its format. It also keeps the
selected browser consistent with the Super+F binding.

Check commands without changing the desktop:

```sh
python3 "${XDG_CONFIG_HOME:-$HOME/.config}/waybar/workspace_session.py" --check
```

Apply to the active dotfiles from a normal desktop terminal:

```sh
python3 dots/hyprland/apply-workspace-launcher.py
```

This uses the same panel updater as the notification button. It accepts both the
original panel and the notification-button version, preserves backups and reloads
Waybar/Mako. Existing notification controls are retained. `--check` validates the
update without writing. Only the panel files/scripts are changed; Hyprland config
does not need new permanent window rules or a reload.

The helper is retained for older copies of the original panel. For a personalized
Let installation, rerun Let with the dots component instead; custom
profiles may intentionally differ from the legacy update hashes.

Fastfetch устанавливается вместе с дотсами: пакет `fastfetch` и сохранённый
конфиг `~/.config/fastfetch/config.jsonc` с белым логотипом Arch.

## Обновление из Settings

**Super+I → About** показывает установленную версию и при открытии проверяет
последний стабильный [GitHub Release](https://github.com/ra1zzzengpt/Homelet/releases).
**Check for updates** повторяет проверку. **Update to …** появляется только для
более новой версии: `3.0`, `v3.0` и `3.0.0` равнозначны. Обновление дотсов не меняет
плагины IDE, профили браузеров или APK. Для перехода со старой установки без этой страницы
один раз примени `apply-material.py` из раздела выше и заново открой Settings.

Сохрани правки виджетов. По нажатию Settings скачивает архив выбранного тега и
запускает его `apply-material.py` с правами текущего пользователя. Обновляются
файлы из `material-update.json`, включая Fastfetch, скрипт снимков экрана и
модули Waybar, без `git pull` и переустановки системных пакетов. При изменении
патча Material Hyprlock обновлятор пересобирает уже установленную локальную
сборку Let во временном каталоге. Системный Hyprlock не заменяется. При
конфликте с локальными правками запись не начинается. Резервная копия в
`~/.local/state/homelet/material-backups/` включает и сведения о версии.

Если установлен SDDM, рядом с обновлением доступен **Apply Let login screen
(SDDM)**. Для установленной темы Let он уже включён. Если файлы отличаются,
после проверки рабочего стола Polkit запросит права только для установщика
темы из выбранного релиза. При отмене авторизации откатывается всё обновление.
Старая тема сохраняется отдельно в `/var/lib/homelet/sddm-backups/`. Новая
тема появится при следующем входе: перезапуск SDDM завершил бы текущую сессию.

Hyprland перечитывает конфигурацию и запускает заново обои, виджеты, трекер
рабочих столов и оба наблюдателя буфера обмена. Перезапускаются работающие
штатные Waybar и Hypridle, активный пользовательский агент Polkit; Mako и Kitty
перечитывают конфиги. При сбое применения выполняется откат и повторная
загрузка прежней конфигурации. После успеха Settings заново открывается на
About. Текущая сессия и активный Hyprlock не завершаются.

Версия обновления в Settings берётся из тега GitHub Release. При установке
из архива используется `dots/hyprland/VERSION`, из Git — ближайший числовой
тег, если он новее этого файла. См. [подготовку релиза](../../docs/RELEASING.md).

## Отдельная установка и регулярные обновления

```sh
bash dots/hyprland/install.sh
```

Мастер устанавливает только дотсы и их зависимости. Настройки сохраняются в
`~/.local/state/homelet/dots-settings.json` с закрытыми правами (учитывается
XDG_STATE_HOME). При первом запуске используются настройки прежнего общего
установщика, если они есть. Сохранённые город и координаты можно оставить без
повторного ввода. Для изменения настроек снова запусти команду без флагов.

Обновление после получения изменений репозитория:

```sh
git pull
bash dots/hyprland/install.sh --update
```

`--update --dry-run` показывает план; `--update --yes` пропускает итоговое
подтверждение. Настройки погоды, сервера, монитора и приложений берутся из
сохранённого плана. Ручные изменения управляемых конфигов заменяются, поэтому
персональные параметры меняй через мастер. Перед заменой создаётся резервная
копия; откат: `bash dots/hyprland/install.sh --restore`.

### Authentication and power motion

SDDM masks passwords immediately. Centered tiles and flowers settle into dots
just like the Material Hyprlock renderer. The login form fades/scales in and out, buttons respond to presses,
and session menus fade. Confirmed power actions play a short exit transition.
Hyprlock uses the same password symbol, with animated input colours, dots and
lock/unlock fades. The desktop power menu reveals its controls and displays
an animated busy indicator only after explicit confirmation.

### Material password shapes and desktop-to-lock transition

`tools/build-material-lock.sh` builds the pinned upstream Hyprlock v0.9.7 revision
with `tools/material-lock.patch` and installs it in `~/.local/lib/homelet/hyprlock`.
It requires the upstream CMake/C++ build dependencies (the installed Hyprlock
development libraries, Wayland, EGL, PAM, Cairo/Pango, xkbcommon and sdbus-c++).
The patch changes only rendering: the `✦` password indicator becomes a sequence
of geometric shapes, and foreground widgets slide/scale into place over the
upstream desktop screenshot crossfade. Symbols depend on position, never on
password content. Authentication and session-lock handling remain upstream.

`hypr/material/lock.sh` uses this local build, falling back to `/usr/bin/hyprlock`
when it is absent or cannot run. Super+L, the power key, the power popup and
Hypridle use the helper. Existing personal bindings and idle timeouts are
preserved by the updater. Restart Hypridle after changing its command.
After system library upgrades, rebuild the local binary if necessary.
To revert the custom renderer, remove `~/.local/lib/homelet/hyprlock`; the
regular secure lock and a single repeated mask symbol remain available.

SDDM keeps the native Qt password field. `PasswordFeedback.qml` receives only
the length and animates each new mark for 420 ms. Long entries show a sliding
window of marks without limiting the password. Apply with `sudo bash dots/hyprland/install-sddm.sh`;
the running session is not restarted. GTK widgets share quiet
background shapes in `waybar/material_surface.py`; volume and brightness include
a large percentage, a rotating flower and a thick slider.

Upstream reference: [Hyprlock renderer](https://github.com/hyprwm/hyprlock/tree/v0.9.7/src/renderer).

### Palette picker and local system statistics

**Super+Shift+W** opens Colors: Monochrome, Sage, Forest, Ocean, Lavender,
Sand, Burgundy, Copper, Lagoon, Indigo, Plum and Lime. The selection applies to the panel, GTK widgets, wallpaper picker and
window borders. Wallpaper images, SDDM and terminal application themes keep
their own colours. The choice is saved in `$XDG_STATE_HOME/homelet/palette.json`
(default `~/.local/state/homelet/palette.json`); generated `waybar/colors.css`
and `hypr/material/colors.lua` survive visual updates.

Click **CPU** or **memory** on Waybar for a live popup: a 60-second graph of
the selected metric, per-core activity, RAM/swap, root filesystem usage, load
and uptime. Collection starts on opening and stops on closing. Custom click
actions already assigned to these indicators are preserved. Opening and
closing windows now use distinct scale/fade timings, with separate layer
entry/exit and focus-change fades.

### Desktop widgets

Open **Let Settings** (**Super+I** or **Power** menu → **Settings**) → **Desktop widgets** → **Open editor** (or choose a screen).
The fullscreen editor shows that monitor's wallpaper. Select **Weather**,
**Bubble clock**, **Equalizer**, **CPU**, **GPU**, **Memory**, **Storage** or
**Battery** from the list and click **Add**. Drag a widget to move it; the
lower-right handle scales it uniformly from 70% to 200% of its base size. The
⟲ / ⟳ toolbar buttons (or the `[` / `]` keys) rotate the selected widget in 15°
steps; the angle is stored with the layout. Screen bounds take priority. Widget backgrounds are transparent; only the
selected widget has a frame in the editor. Older layouts retain their positions
and use the new aspect/size limits without being rewritten until Save. **Remove** / Delete removes the selection.
**Save** commits the layout; **Cancel** / Esc discards changes. Multiple
instances of each widget are supported (up to 32 per monitor).

Saved widgets sit above the wallpaper and below application windows, with
click-through surfaces. They appear on every workspace on their monitor.
Positions/sizes are normalized and stored per connector in
`$XDG_STATE_HOME/homelet/widgets.json` (default `~/.local/state/homelet/widgets.json`).
Disconnected monitor layouts remain saved. Monitor selection is based on
Hyprland connector names; moving a display to a different connector may require
setting up that connector's layout. No widgets are added until you save them.

Weather shares `waybar/weather.json` with the panel, updates every ten minutes
and keeps its last reading in memory when offline. Its transparent two-column layout shows
the current and apparent temperatures, palette-colored day/night symbols,
the next four hours, city and daily high/low from [Open-Meteo](https://open-meteo.com/en/docs).
The Bubble clock stacks hours above minutes in local 24-hour time, matching
[the reference](../../apps/wear-os/watchfaces/clock.jpg). It pairs the bundled Let Bubble font (SIL OFL,
`hypr/material/FONT-LICENSE.txt`) with custom vector outlines for 0 and 2.
The four shades follow the shell palette. Only the desktop clock includes a
date caption; the lock screen has a separate date widget.

Equalizer is an audio **visualizer**, not an audio-effects control. It uses
[CAVA's raw output](https://github.com/karlstav/cava/blob/master/example_files/config)
from the default PulseAudio/PipeWire **output monitor**, never the microphone.
CAVA starts only while a visualizer is present on a connected screen or in the
editor, sleeps on silence and stops when no visualizers remain. Missing CAVA or
audio output is shown on the card; install `cava` to enable it. The desktop
renderer starts with Hyprland and uses the existing GTK/layer-shell stack.

System widgets collect data in a worker only when a corresponding widget is
placed on a connected monitor or shown in the editor. CPU and GPU need two
samples before displaying utilization. Memory shows used/total RAM and swap;
Storage shows the root filesystem; Battery shows charge and status.

GPU uses a driver busy counter or NVIDIA telemetry when available. On Intel,
`User engines` is a bounded sample of readable DRM clients owned by the current
user, plus current frequency if available; it is not guaranteed whole-device
utilization. Dedicated VRAM is shown only when the driver reports it. Missing
telemetry displays `—`, not a fabricated zero.

Contributor guide for new widget types: [AGENT.md](../../AGENT.md).

### Live shapes and wallpaper colors

The desktop editor also offers **Live · Sparkles**, **Live · Bloom** and
**Live · Orbit**: drifting stars, a rotating flower and orbiting dots. Add,
position and scale them like other widgets. They use the current palette and
remain transparent and click-through. Animation runs at about 30 fps only while
these widgets exist on a connected screen or in the editor. CPU, GPU, memory,
storage and battery use Serpantinum-inspired wavy rings; readings transition
smoothly over 0.8 seconds and unavailable readings remain unknown.

Open the wallpaper carousel with **Super+W** and use **Wallpaper colors**:

- **Original** restores the image's original colors.
- **Black & white** removes color and preserves luminance.
- **Theme colors** maps the same composition to the selected shell palette.
  Changing colors with **Super+Shift+W** also updates the wallpaper. Monochrome
  keeps the wallpaper grayscale; the other palettes add their corresponding colors. This is the default for existing and new installations.

The filter immediately affects the current wallpaper and thumbnail previews,
and stays selected when applying another image. The source is saved separately
in `~/.local/state/homelet/wallpaper/source.png`; `current.png` is the rendered
version. Switching effects or palettes always starts from the source, so edits
are reversible and colors do not accumulate. Existing installations preserve
their current image during migration. Changes use the selected wallpaper
transition; the original file in your wallpaper folder is never overwritten.

### Lock screen editor

Open **Let Settings** (**Super+I** or **Power** menu → **Settings**) → **Lock screen** → **Edit lock screen** (or choose a monitor). This is a separate
layout from the desktop: drag the clock, date, password field, user/layout label
and unlock hint, resize them proportionally, and add any existing widget.
**Save** applies to the next lock; **Cancel / Esc** discards the edit. The password
field can move and scale but cannot be deleted or duplicated. It stays above
other widgets. Other labels and the clock can be removed and re-added.

The Bubble clock now derives all four digit shades and its outline from the
selected color scheme. Live shapes include **Sparkles**, **Bloom**, **Orbit**,
**Clover**, **Ribbon**, and **Constellation**, available on both desktop and lock.
Lock artwork is rendered at the monitor's pixel scale; animated lock images
refresh up to 20 fps, while weather and system data retain their normal polling
intervals. Missing readings remain unknown. The editor's password field is only
an illustration: actual password input, authentication and session ownership
remain in Hyprlock.

`~/.local/state/homelet/lock-widgets.json` stores per-monitor layouts, preserving
disconnected displays. The desktop daemon prepares native Hyprlock config and
initial images in `$XDG_RUNTIME_DIR/homelet-lock`. `lock_session.py` starts the
locker before starting the artwork worker, and stops that worker on unlock.
The worker creates no windows and handles no input. If artwork fails, the native
password field remains usable. A cold start without prepared files uses the
regular `hyprlock.conf`.

The custom build adds a rotating lock emblem and a staged scale/fade transition
inspired by [Caelestia's lock surface](https://github.com/caelestia-dots/shell/blob/main/modules/lock/LockSurface.qml).
The transition runs after session locking; there is no decorative delay before
input is secured. Run `bash dots/hyprland/tools/build-material-lock.sh` from the
repository root to build it. Builds use separate caches per patch revision.
The stock Hyprlock fallback uses the same saved layout and updates widget images
once per second, with upstream fade animations. Per-monitor layouts are prepared
for the connected displays before locking; displays attached during an active
lock receive their edited layout on the next lock.

### Let Settings

Use **Super+I**, the **Let** logo next to System, or **Let Settings** in the app
launcher. The sidebar lists all pages under Desktop, System and Services. **Ctrl+F**
focuses the search field, **Enter** opens the first result and **Esc** clears the search.
Search accepts English and Russian keywords.

| Section | Controls |
| --- | --- |
| Appearance | Twelve palettes, original/grayscale/theme wallpaper colors and the local wallpaper picker |
| Displays | Per-monitor scale from 0.75 to 3.0, applied live and saved for future logins |
| Desktop widgets | Per-monitor widget overview, quick removal, editor launch and widget gallery |
| Lock screen | Idle timeout, live lock preview, per-monitor layout items, reset and lock widget gallery |
| Waybar | Show/hide and reorder left, center and right modules, workspace buttons, date, time and weather |
| Shortcuts | Create, change and delete shortcuts, including stock ones, and browse every active shortcut |
| Sounds & motion | Widget sound levels, custom button clicks and animations |
| Keyboard & touchpad | Input languages, language shortcut, tap and scrolling behavior |
| Services | Weather, GitHub, Server and Dev session each have a separate page |
| About | Installed version, GitHub release updates, shortcuts and configuration locations |

System changes write `~/.local/state/homelet/system.lua`, which
`hypr/config/settings.lua` loads after the stock options. The lock timeout is
edited in the live `hypridle.conf` so personal listeners stay intact; other
listeners are never rewritten. Every system change reloads Hyprland, restarts
Hypridle and rolls back both files if Hyprland rejects the result.

Scale overrides are stored in `~/.local/state/homelet/display-scales.conf`.
`display_settings.lua` overlays scale on the existing monitor rule, preserving
its other fields and leaving `host.lua` untouched. Failed scale changes revert
to the preceding value; unsupported scales are not saved. Disconnected monitors
retain their saved overrides. This is display scaling, so it affects the entire
output rather than only Settings.

In **Waybar**, drag the panel in the miniature desktop to any edge, or use the
four edge buttons. Left and right use a vertical strip with upright icons, a
stacked clock and compact temperature, CPU and memory readouts. Moving back to
the top or bottom restores the horizontal labels.

Drag modules between the three sections and **Hidden**. To move one without
dragging, select it, then click another module to insert before it or **+**
to append. **Workspaces** and **Date & weather** edit the contents of those
groups. The preview uses sample values; changing tabs keeps the draft.
**Cancel** discards it. **Save** backs up the config in
`~/.local/state/homelet/settings-backups` and reloads Waybar, preserving
personal commands and untouched groups. The current Settings panel supports Let's single-bar, JSON-formatted
`config.jsonc`; custom multi-bar files or added JSONC comments are left untouched
and reported as unsupported. Hiding the power menu does not remove access to
Settings: **Super+I** and its app launcher entry remain available.

**Mouse** saves sensitivity, wheel speed, acceleration, natural scrolling and
left-handed mode by Hyprland device name. **Reset** removes only that pointer's
profile. These are desktop settings, not firmware DPI or polling rate. With an
Attack Shark R5 Ultra, drag the model to rotate, scroll to zoom and double-click
to reset. Hover **Back**, **Forward** or **Middle** to locate the button and
click to create a shortcut. Shortcuts apply to all mice; only the side buttons
can be assigned without modifiers. Use the same dialog to bind wheel directions.

**Waybar → Microphone** shows the default input's mute state. Right-click to
toggle mute or scroll to adjust input volume. Click for input selection, level,
mute and individual capture streams. Playback monitors are excluded. The panel
reads PulseAudio metadata without recording audio. A default FIFINE input adds
an interactive AM8-style model; the ring shows system mute, not hardware status.
The model is illustrative: some devices report only the brand. Both 3D views
follow the shell palette and fall back to icons without OpenGL 3.3.

**Shortcuts** changes shortcuts without editing the managed configuration. Binds
are stored in `~/.local/state/homelet/keybinds.json` and rendered to
`~/.local/state/homelet/keybinds.lua`, which `material/bindings.lua` loads on
every config parse. Adding, editing or removing a bind reloads Hyprland and rolls
the change back if Hyprland rejects the combination. Every shortcut in the
**Active shortcuts** list has **Change** and **Delete** actions; **Change** opens
a dialog prefilled with the modifiers, key, command or stock action, label and
repeat flag. Saving keeps the bind ID. Changing or deleting a stock shortcut
writes an override in the state file, preserves the stock action when only the
key changes, and uses `hl.unbind` before rendering the override. The managed Lua
files stay untouched, and deleting the override restores the stock shortcut.

With a **Keychron Q11 ANSI** connected, opening **Shortcuts** shows an
interactive, palette-matched keyboard. Use **Split** to change the view. Lit bars
mark active shortcuts for the selected modifiers. Hover for the action or click
to fill **New keybind**; nothing is applied until **Add keybind**. The map uses
the QMK Windows base layer, not a live firmware readout. For remapped keys or
M1–M5, enter the XKB name your firmware actually sends.

The widget gallery now includes live **Comet**, **Pinwheel** and **Ripple**, plus
the Pixel Material You cookie family — **Cookie 4 / 6 / 7 / 9 / 12**, **Puffy**
and **Sunny** — which rotate slowly on the desktop. Static **Diamond**,
**Soft diamond**, **Hexagon**, **Triangle**, **Arch**, **Starburst** and
**Heart** do not start an animation timer. Every widget can be rotated in the
editor with the ⟲ / ⟳ buttons or the `[` / `]` keys. All shapes also work in the
lock editor and follow the selected palette.

### Services and panel layout

Open **Super+I** and select **GitHub**, **Server**, **Weather** or **Dev session**
to configure each widget. **Waybar** controls panel modules and their order. Enable their panel modules
after saving. Each application can be disabled or assigned a workspace from 1–99.
The installer no longer asks for these personal values or monitor scale.

**AI Chat.** Press **Super+Z** to toggle the left-hand DeepSeek Flash drawer on
the active display. Set your API key in **Settings → Services → AI Chat**. The
key is shared with Translator; saving a key does not switch your translation
provider. Deleting it removes it for both services and returns DeepSeek
translation to Google. The key stays in the owner-only `translator.token` file
outside desktop backups.

Replies render Markdown locally, including headings, lists, quotes, tables,
links and highlighted code blocks. **Copy code** copies just the code, without
fences or the language label. **Copy** next to the author copies the complete
original Markdown. Raw HTML is displayed as text; embedded images are never
fetched. Older installs can add the parser and syntax highlighting with
`sudo pacman -S --needed md4c gtksourceview4`.

Type a message or attach an image with **File**, **Paste image** or **Ctrl+V**.
Check the preview before sending; **Remove** detaches the image. **Enter** sends,
**Shift+Enter** inserts a newline. **Send** shares the message, the actual image
(resized locally, without original metadata) and recent conversation with
`deepseek-flash` via the [DeepSeek API](https://api-docs.deepseek.com/guides/vision).
API usage may be billed. The model receives up to 12 previous turns and up to
four images including the current attachment.

Use **↔** to switch between compact and wide layouts or drag the handle on the
right edge. **Esc** and **Super+Z** close the panel without deleting the chat.
Completed messages and their sent images are stored locally in the owner-only
`$XDG_STATE_HOME/homelet/ai-chat.sqlite3` (default `~/.local/state/homelet/ai-chat.sqlite3`),
not in Let backups. Reopening restores the latest 12 exchanges without another
API call; choose **Load earlier messages** to read older ones. **Clear** deletes
the entire local conversation, including images and older pages.

**Translator.** Press **Super+X** to toggle a centered translator panel on the active
display. Type text in the left field and choose the source language (**Auto**
detects it) and target language; the translation appears in the selectable right
field. By default, auto-translate sends the input after a 450 ms pause. Disable it
for manual translation with **Ctrl+Enter** or **Translate**. Use the swap button
to exchange languages and text, **Clear** to start over or **Copy** to copy the result. The active service is
shown in the panel, and **Settings → Services → Translator** selects the
provider and auto-translate preference.

Copy a photo or screenshot, then press **Ctrl+V** in the left field or click
**Paste image**. Tesseract reads the image locally and inserts editable text at
the cursor, replacing any selection. Only the text goes to the provider, under
the same auto-translate setting. **Auto** uses English and Russian OCR; for
another language install its Tesseract data (e.g. `tesseract-data-jpn`) and
choose the source language before pasting. On older installs, run
`sudo pacman -S --needed python-pillow tesseract tesseract-data-eng tesseract-data-rus`.

The default provider is free, unofficial Google Translate with no key. It has no
guaranteed quota or availability and may rate-limit or change without notice. You
can select **DeepSeek** instead and save your own API key in Settings →
Services → Translator; the key is stored separately in the state directory, is
never shown again or logged, and usage may be billed according to DeepSeek's
terms. The text you submit is sent to the selected online provider; no automatic
fallback sends it to the other provider. The panel never reads the clipboard
automatically or stores translation history.

The Shapes gallery uses MaterialShapes cubic contours; select a shape in the
editor and use **Animation · On / Off** to choose still or animated rendering.
Existing layouts retain their IDs and default animation behavior.

The panel follows [Serpantinum](https://github.com/ilyamiro/serpantinum)'s layout:
workspaces and media on the left, date/weather and metrics in the center, tray
and system controls on the right. Dev stays immediately after the workspaces.

SDDM bundles the Bubble font. Its X11 setup enables libinput touchpad tapping
using xinput on the greeter display. This does not configure a Wayland greeter.
Reinstall the SDDM theme to apply these changes; the running login service is
not restarted.

Panel popups open beneath the click on the corresponding monitor, clamped to
the screen edges. Wi-Fi and Bluetooth keep that position through nested menus.

Settings → Waybar → Workspace style switches between numbers, application glyphs
and a combined view. Each open window gets a glyph; pills expand after two windows,
with a +N overflow after six. Unknown applications use a generic window icon.

Dev session supports installed desktop applications and custom commands. Set a
unique name, command, window class (from `hyprctl clients`) and workspace 1–99.
Quoted command arguments are preserved; the launcher reuses matching windows.

To show weather next to the time, enable **Weather** under **Settings → Waybar →
Date & weather**. Set the location separately under **Settings → Weather**.
Waybar weather uses a larger tinted condition icon and bold gradient temperature,
inspired by [Serpantinum's bar weather face](https://github.com/ilyamiro/serpantinum/blob/master/src/quickshell/bar/faces/weather/WeatherFace.qml).
The [full face](https://github.com/ilyamiro/serpantinum/blob/master/src/quickshell/widgets/faces/weather/WeatherFaceFull.qml)
inspired the shared Cairo design on the desktop, lock screen and Waybar.
Click for a five-hour forecast, wind, humidity and the next hour’s precipitation
probability. No Serpantinum QML code is bundled. The optional button sounds are credited below.

Mullvad VPN is visible in Waybar by default. An open lock means disconnected;
a closed lock and country means connected. Transitional, blocked and unavailable
states have separate indicators. Click for connect/disconnect/reconnect and a
country selector backed by `mullvad relay list`. Install and sign in to Mullvad
first; the panel uses its existing local daemon and never stores account credentials.
Hide or reorder it in Settings → Waybar. Applying updates introduces the module
once and preserves subsequent visibility choices.

Eight additional information widgets are available in the desktop and lock-screen
galleries: GitHub activity (20-week heatmap), GitHub streak, Server overview
(CPU/RAM/root disk), Server traffic, Containers, Calendar, Network traffic and Uptime.
GitHub uses the public contribution calendar, which includes more than commits;
intensity levels are not presented as commit counts. Settings → GitHub sets the
username, and Settings → Server configures the existing Let server agent.
Unavailable metrics remain unknown. Server widgets share one request every ten
seconds; GitHub uses its existing six-hour cache. Local traffic shows deltas over
all non-loopback interfaces (tunnels can count the same traffic twice).
Collectors run only for visible widgets or an active editor and stop publishing
when the renderer exits. No account tokens or example metrics are saved in layouts.

Settings opens with Hyprland's native window animation and a brief rotating
Material emblem. Only the cached 144 × 144 emblem is redrawn; the full GTK
interface is never rescaled or repainted for animation. It respects the System
animation preference, and the emblem also respects GTK's reduced-motion setting.
Its callback and image are released at completion or window close.

The Material updater also installs the session launcher and restarts the workspace
publisher so panel-style changes work immediately after an update. It refuses to
restart while a widget editor is open; save or cancel that editor first.

Mullvad's popup shows a single state-aware Connect / Disconnect / Cancel action,
a reconnect shortcut, and a collapsible country picker with search. Selecting a
country does not reconnect until **Connect to…** is pressed. Background status
refreshes preserve the selection and leave controls usable.

The power button opens a right-hand system drawer inspired by
[Serpantinum's SystemPanel](https://github.com/ilyamiro/serpantinum/blob/master/src/quickshell/syspanel/SystemPanel.qml),
with time/date, Wi-Fi, Bluetooth, Mullvad VPN, Do Not Disturb, volume/mute,
backlight brightness and playback controls for the active Waybar media player.
The tiles toggle their services directly. Unavailable devices are disabled.
Quick settings and Mako notifications scroll together; lock/restart/shutdown
stay at the bottom. Restart and shutdown still require confirmation. Notifications remain
in Mako's memory (up to 30 by default), never in a second on-disk archive. Existing
custom history limits are preserved. **Settings** now has its own Let mini-logo
button beside the system button in Waybar; it is no longer a power-menu action.

Waybar's default audio area is now a compact media capsule: track title and artist,
plus a separate play/pause button. It follows MPRIS metadata/status events through
Playerctl, prefers a playing instance, and controls exactly the displayed player.
It stays hidden when no player is playing or paused. The desktop visualizer is
unchanged. Upgrades replace the stock panel equalizer in place while preserving
custom commands and disabled-module choices.

Click the track title in Waybar for the media panel: player selection, previous/next, play/pause and elapsed time. Controls follow the selected MPRIS player’s capabilities.

**Super+V** opens **Let Vibe** full-screen on the current monitor. The active
track's cover art fills the screen with cinematic color grading and edge
vignetting, flanked by a pair of 2.5D monolith speakers that slam into place
with a synthesized glass-shatter impact sound and react violently across stereo
bass, mid, treble, and kick transients. Vibe uses `parec` (from `libpulse`) only
while open, never the microphone, and does not save audio. Set
`HOMELET_VIBE_MUTE=1` to silence the opening shatter impact. Press **Super+V**
or **Esc** to close.

Cover artwork uses the active player's Spotify image or track ID (via Spotify
oEmbed), then local cover art or a dark studio fallback. Native Spotify playback
needs no key. For players that only provide a title and artist, an optional
`HOMELET_SPOTIFY_TOKEN` Web API access token enables Spotify search by those
fields. Never put a token in a keybind, tracked config or command line.

When the player doesn't supply timed text, Vibe searches LRCLIB by track title
and artist. Synced lyrics animate smoothly in the center between the speakers,
with a glowing active line, track progress header, and instrumental pulse dots.
The display follows pause and seeking. Use the scroll wheel if the text has no
timestamps or the player doesn't report a position. Set `HOMELET_VIBE_OFFLINE=1`
to use only local art and lyrics supplied by the player, without network lookups.

The GitHub popup lists the five latest public authored commits below the contribution calendar. Click a commit to open it on GitHub. Results depend on GitHub search indexing and unauthenticated API rate limits.

Server popup → **Open SSH** launches Kitty with the configured host and SSH port. The host can be an SSH config alias or `user@host`; authentication stays in the terminal. With only an agent URL configured, set the SSH host in Settings → Server first.

Settings has a search field (**Ctrl+F**, **Esc** to clear). Search page names or setting keywords in English or Russian, then select a result to open its section.

**Super+C** opens clipboard history with text search, image thumbnails, All/Text/Images/Pinned filters and per-entry deletion. Click an entry or press Enter to copy the first result, then paste normally. ☆ keeps a separate pinned copy; × on a pin unpins it. Text and image watchers share the existing 200-item Cliphist database; pinned copies live privately in `$XDG_STATE_HOME/homelet/clipboard-pins`. Previews and pinning support entries up to 20 MB. Escape closes without changing the clipboard.

The wallpaper picker spans the bottom of the monitor and adapts the number of visible previews to its width. Arrow keys browse; select a preview and press Enter to apply.

Clipboard history opens at a fixed top-center position below Waybar on the current monitor. Pin and delete controls sit side by side, vertically centered alongside each entry.

On a wired connection, click the Waybar network module or the drawer’s **Ethernet**
tile for a world map of established TCP connections. Bright dots follow the
direction of observed byte changes, dim dots mark open connections. Hover a
country marker for its name and TCP count. Download and upload rates include
all Ethernet traffic. **Show Wi-Fi** and **Show Ethernet** switch views on
mixed systems without disconnecting either adapter. The map follows the Let
animation setting and stops sampling when the popup closes or switches to Wi-Fi.

The small **LARP** toggle in the lower-right corner simulates 36 busy routes
with inland destinations. Speeds remain real. Toggle it again to return to live
connections. Reopening the map always starts in live mode.

The origin is the configured Weather location or an approximate time zone point.
The map samples `ss` once a second, matching local addresses on this adapter.
When Ethernet is the default uplink it also includes active WireGuard/TUN
addresses (**Includes VPN**); the actual tunnel route may differ. The map shows
up to 20 estimated countries, **not** packet paths or server locations. Short
connections and UDP/QUIC may not be visible. If there is adapter traffic but
no mappable connections, dashed paths labelled **Illustration** use simulated
destinations. There is no packet capture, DNS lookup, IP upload or history file.

IP geolocation by [DB-IP](https://db-ip.com/) (IP to Country Lite, CC BY 4.0).
The map uses Natural Earth data. See [sources and rebuild notes](config/waybar/NETWORK-SOURCES.txt)
for the bundled offline snapshot.

Click the Wi-Fi module to open the network panel: signal strength, frequency, security, live adapter traffic and NetworkManager connectivity status. Expand **Connection details** for IP addresses, gateway, DNS, access-point address, channel and advertised AP rate. Search nearby networks, scan, toggle Wi-Fi, or select a network to connect/disconnect. Enter a password inline for a new personal network, or leave it empty to use a saved profile; enterprise Wi-Fi requires a preconfigured profile. Traffic refreshes every five seconds while the panel is open and is not an internet speed test.

Password feedback on the Material lock screen now briefly expands a geometric shape, then settles into a compact round dot (420 ms). This is an independent native rendering adaptation inspired by [Caelestia's InputField](https://github.com/caelestia-dots/shell/blob/main/modules/lock/center/InputField.qml). Only display length and timing affect the artwork; password handling and authentication remain upstream Hyprlock. Stock fallback uses ordinary dots. Rebuild with `bash dots/hyprland/tools/build-material-lock.sh` after updating the native patch.

The Bluetooth module opens a Material device panel with adapter selection, search, an eight-second discovery scan, connection status and device-reported battery levels. Select a device to connect, disconnect or forget it (with confirmation). Pairing PINs, numeric comparison and keyboard codes are handled inside the popup using an application-scoped [BlueZ agent](https://bluez.readthedocs.io/en/latest/agent-api/). Connected audio devices expose the profiles actually available through PipeWire/PulseAudio; select a profile and press **Apply profile**. Battery and audio controls appear only when the device/service provides them. Closing the panel cancels pending pairing and releases its discovery session.

The volume popup includes an output picker and individual playback-stream sliders with mute controls. Choose an output and press **Use output**; the optional checkbox moves apps playing through the previous default output, preserving streams routed elsewhere. The 100% mark indicates normal volume; sliders allow amplification up to 150%. Applications appear while they have a playback stream, and multiple streams from one app retain their media titles.

The desktop **GitHub activity & commits** widget uses a larger 560×460 base layout: a full-year contribution calendar and five recent public authored commits with repository, short hash and date. Commit subjects are ellipsized at a readable font size. The commit feed has a shared ten-minute cache and keeps its last successful results offline; contribution levels remain distinct from commit counts.

Click the battery module for charge state, estimated time remaining/until full, power draw, battery health and full capacity. **Power saver**, **Balanced** and **Performance** buttons use the profiles supported by the installed power-profiles-daemon-compatible service; unsupported or inhibited modes are disabled. Expand details for design capacity, cycle count, voltage and any reported charge limit. UPower supplies the estimates; when its time estimate is unavailable, a current energy/rate estimate is used only while charging/discharging. Unknown measurements stay blank. Data refreshes every 15 seconds while open, and no profile changes until a button is clicked. New Let installations include UPower and power-profiles-daemon.

### Application search

**Super+D** toggles the bottom application panel. Its concave shoulders join a thin
bottom screen edge; the search field sits below the results. Type to filter, use
**↑/↓** to select, **Enter** to launch, or **Esc** to close. Colors follow the
Fuzzel palette. Fuzzel remains available for connection menus.

### Widget sounds

**Settings → Sounds & motion → Widget sounds** has separate switches and volume sliders
for **Typing sounds** and **Button sounds**. Both default to 55%; 0% is silent.
Adjusting a slider previews the selected sound. Changes apply to open Let GTK
windows without changing the system output volume or restarting Hyprland.
**Click sound** offers the synthesized Let click, the original Serpantinum
button and Quick panel clicks ([credits](config/waybar/SERPANTINUM-SOURCES.txt),
[AGPL-3.0-or-later](config/waybar/SERPANTINUM-LICENSE.md)), or **Import…**.
Import copies the first second of local PCM WAV audio (up to 16 MB) to
`$XDG_STATE_HOME/homelet/button-custom.wav`; with FFmpeg installed, formats
such as MP3, OGG and FLAC also work. Playback uses `pw-play` or `paplay`.
The entire rounded button frame ripples outward for 175 ms on press. It follows
**Sounds & motion → Animations**, independently of the sound switches.


### Multiple monitors

Application search, the wallpaper picker and the widget screen chooser open on
the output under the pointer. The focused output is used if the pointer is in
a gap between displays. Panel menus and the system drawer use the clicked
output. Invoking the same menu on another output opens it there; invoking it
again on the same output closes it. Transient menus close if their output is
unplugged.

Output selection uses Hyprland coordinates and connector names, including
negative positions, rotated displays and mixed scales. Desktop and lock widget
layouts remain separate per connector (Settings → Displays); unplugging a
monitor preserves its saved layout. Wallpapers already cover every connected
output and follow hotplug. Waybar has no output filter by default.

To update an existing installation, run from the updated repository:

```sh
python3 dots/hyprland/apply-material.py --check
python3 dots/hyprland/apply-material.py
```

Close any open menus before applying the update. Personal monitor rules in
`~/.config/hypr/host.lua` and saved widget layouts are preserved.

### Let Key Stats

The keyboard button next to App Activity counts presses today. Hover for the
exact total and the last 60 seconds. Click to open **Key Stats** centered on the current monitor, like App Activity.
Click again or press Esc to close. The launcher shortcut opens the same panel.
Choose day, week, month or year, switch between
Grid, Bars and Line, and select a day to inspect its hours. Records include
busiest hour in the selected period, best day and the current daily streak.

The module uses Hyprland's Lua `input.keyboard.key` event (tested on 0.57.2).
It counts press transitions, including modifier keys, not mouse clicks, typed
characters or client-side key repeats. No root, input group or device access.
Lua ignores key codes and event timestamps. The module checks the compositor
lock state once per second and discards batches on lock or unknown state. A
single writer across outputs stores only date, hour and press count in
`$XDG_STATE_HOME/homelet/key-stats.sqlite3` (default `~/.local/state/homelet/`).
The rolling minute is not saved. Counts near an hour boundary can fall into
the next hour because the panel samples totals rather than individual events.

**Pause** persists across restarts. **Clear history** asks for confirmation.
Removing Key Stats from every Waybar output stops counting; keeping the
panel open does not start collection. An ellipsis indicates that
Hyprland is locked, starting or lacks the required Lua event.

### App activity and GitHub dashboards

App activity starts automatically at login, even with no widgets or panels open.
Use **Settings → System → App activity → Track app activity** to turn it off or
back on. The same page shows the exact database path with **Copy path** and
**Open folder** actions. The switch and Waybar’s **Pause / Resume** share one
preference, retained across restarts. Turning tracking off preserves history.

Click the bar chart in Waybar to open the dashboard in the center of that
monitor. It slides in from the top when compositor animations are on.
**Week** opens with a Monday-first 7 × 24 grid. A brighter square means more
focus time. In **Day** each full square represents ten minutes of accumulated
focus in that hour, not a particular ten-minute interval. **Month** and **Year**
show one square per day. Hover for details or select a day to inspect its hours.

Switch between **Grid**, **Bars** and **Line**. The graphs use hours for Day,
days for Week and Month, and months for Year. Select a month on the annual
graph to open it. Click an application to filter the chart, or **All apps** to
reset it. Summary cards always describe the whole period. Use the arrows for
history or **Today** to return to the current day. **Pause** stops collection;
**Clear history** requires confirmation.

For a transparent, non-interactive daily grid with today's four most used apps,
choose **Settings → Desktop widgets → App activity**. Both views match window
classes to installed desktop entries and local icons. Unrecognized classes use
a simplified label and a theme icon. Nothing is downloaded or added to history.

This measures foreground window time, not keyboard/mouse use: an unlocked app
left in focus can still accrue time. Hyprlock, gaps in observations and suspend
are excluded. The existing workspace helper tracks one focused app across all
outputs. No additional daemon is needed. It saves local date, hour, app class
and duration only, in `$XDG_STATE_HOME/homelet/activity.sqlite3` (default
`~/.local/state/homelet`), in batches of about 15 seconds. The oldest buckets
are pruned on recording after 365 days. No window titles, URLs or keystrokes
are recorded. A normal session reload flushes the current batch before the helper exits.

**GitHub** uses the username in Settings. The dashboard shows contribution
levels, current and best streaks and active days in the last month. Commits,
repositories, open pull requests and open issues link to public GitHub pages.
Additional tabs are requested only when opened. Lists use separate ten-minute
caches, the calendar a six-hour cache; stale results are labeled. No token is
required; GitHub's unauthenticated rate limits apply.

### Waybar hover and click feedback

Let compiles `tools/waybar_motion.c` locally with `gcc`, `pkgconf`, GTK 3 and
JSON-GLib. Hover feedback uses CSS alone. The key counter has no idle fill;
VPN and headset backgrounds reflect connection status. The [G435](#wireless-batteries)
uses its last successful idle reading for up to 15 minutes. The optional CFFI
module gives System a 230 ms press and rebound. Other effects take 420 ms: clock digits cycle
then settle from left to right, the date rolls and the bell swings. Only the
rendering changes; Waybar still owns labels, actions and updates. Draw and
frame callbacks detach at rest, without polling or extra processes. Disable
**Click animations** in Waybar settings or **Animations** in Sounds & motion. The existing workspace focus rotation
is separate. Without build dependencies, the standard icons still work.

### Video wallpapers

**Settings → Appearance → Choose video** loops a local MP4, WebM, MOV or MKV
without sound on all displays. Install `mpvpaper` (optional, AUR on Arch) and
`ffmpeg`. Keep the video in place. **Stop** or selecting a still with Super+W
returns to static mode. The last image remains the lock-screen and missing-video
fallback. No video is copied into the dotfiles.

### Package updates

**Settings → Update** checks Pacman (`checkupdates` from `pacman-contrib`,
using a temporary database) and AUR (`paru -Qua` or `yay -Qua`) independently.
Filter by package or version and refresh either list. Nothing is installed.

### Changelog

Expand **Settings → About → Changelog** for GitHub release notes or switch to
**Commits** to see changes between releases. Search loaded entries by date,
version or text. Load older entries without leaving Settings.

### Desktop backups

**Settings → Backups → Create backup** writes a private, verified ZIP under
`$XDG_STATE_HOME/homelet/desktop-backups` (default `~/.local/state/homelet/desktop-backups`).
It captures selected desktop preferences, not the whole OS. The unencrypted ZIP
can include custom commands and weather coordinates. It excludes SSH, GitHub,
installer secrets, app history and video files. For selective recovery, extract
into a temporary folder, inspect changes, then copy chosen `config/` files into
`$XDG_CONFIG_HOME` and `state/homelet/` files into `$XDG_STATE_HOME/homelet`.
Do not replace release symlinks. Sign in again to reload.

### Pixel widget collection

In **Desktop widgets** or **Lock screen**, choose **Network Graph** for paired
rounded bars above and below a shared baseline. Download and upload share a
scale and the last 40 samples with Network traffic. Dots mark missing history.

**System Uptime** shows days, hours, minutes and local boot time. A 24-tick
sun dial fills over each uptime day. It shares the original Uptime feed.

**Analog Clock** uses twelve scallops, minute pips and a two-tone pair of
hands. It follows local time on the shared minute timer, including on lock.

**GPU Temperature** shows a segmented 0–100 °C gauge and the measured value
from DRM hwmon or `nvidia-smi`. Missing readings stay unknown, not zero.

**Music Player** displays the playing (or paused) MPRIS track, artist, local
cover art and a wavy progress line. Remote artwork is not fetched. When no
cover is available a vinyl motif replaces it. The desktop stays click-through;
use the Waybar media panel to control playback. Add to lock only if you want
track information visible there.
