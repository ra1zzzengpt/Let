<p align="center">
  <img src="docs/assets/let-hero.svg" width="100%" alt="Let · Arch Linux and Hyprland">
</p>

<div align="center">

# Let

**A handcrafted Material 3 desktop for Arch Linux & Hyprland — paired with standalone developer tools for your IDE, server, phone, watch and browser.**

*Start with the full Hyprland desktop, or install any plugin, Android widget, Wear OS watch face, Firefox extension or monochrome theme independently.*

<p>
  <a href="#install"><b>Install</b></a> ·
  <a href="#desktop"><b>Desktop</b></a> ·
  <a href="#waybar"><b>Waybar & Popups</b></a> ·
  <a href="#displays"><b>Displays & Lock</b></a> ·
  <a href="#settings"><b>Let Settings</b></a> ·
  <a href="#hardware"><b>3D Hardware</b></a> ·
  <a href="#server"><b>Server & Docker</b></a> ·
  <a href="#studio"><b>Capture</b></a> ·
  <a href="#jetbrains"><b>JetBrains (14)</b></a> ·
  <a href="#mobile"><b>Android & Wear OS</b></a> ·
  <a href="#firefox"><b>Firefox</b></a> ·
  <a href="#themes"><b>Themes (7)</b></a>
</p>

</div>

---

<table>
<tr>
<td width="50%" valign="top">
  <a href="docs/assets/let-weather.webp"><img src="docs/assets/let-weather.webp" width="100%" alt="Orbital 7-day Weather popup"></a><br>
  <b>7-Day Orbital Weather</b><br>
  Pick any day to inspect its dominant condition, sunrise &amp; sunset arc, and page through hourly forecasts around the center icon.
</td>
<td width="50%" valign="top">
  <a href="docs/assets/let-music.webp"><img src="docs/assets/let-music.webp" width="100%" alt="Serpantinum vinyl Music Player and mixer"></a><br>
  <b>Turntable Media &amp; Audio Mixer</b><br>
  Spinning album artwork, interactive waveform scrubber, live CAVA spectrum, synchronized lyrics, per-app volume sliders and device switching.
</td>
</tr>
<tr>
<td width="50%" valign="top">
  <a href="docs/assets/let-displays.webp"><img src="docs/assets/let-displays.webp" width="100%" alt="Interactive Multi-Monitor Displays Studio"></a><br>
  <b>Interactive Displays Studio</b><br>
  Drag monitors with magnetic edge snapping, live green cursor-crossing indicators, 90°/180°/270° rotation, refresh rates, VRR and 15-second safety revert.
</td>
<td width="50%" valign="top">
  <a href="docs/assets/let-lock-modes.webp"><img src="docs/assets/let-lock-modes.webp" width="100%" alt="Native OpenGL Lock and Unlock Animations"></a><br>
  <b>Native OpenGL Lock Transitions</b><br>
  Switch between <b>Split Gates</b> (top &amp; bottom curtains), <b>Caelestia Lock</b> (rotating squircle-to-fullscreen morph) and <b>Crossfade</b> — keeping real PAM &amp; <code>ext-session-lock-v1</code>.
</td>
</tr>
</table>

### Ecosystem at a Glance

| Component | Highlights | Quick Link |
| :--- | :--- | :--- |
| [**Hyprland Desktop**](dots/hyprland/README.md) | Lua-configured Hyprland, 4-edge Waybar, Pixel Bubble clock, Material Dock, Quick Actions drawer, Displays Studio, native lock animations, Screenshot Studio &amp; Let Clips | [Install &amp; rollback](installers/let/README.md) |
| [**Server Agent**](apps/server/agent/README.md) | Zero-dependency Python + Docker read-only telemetry daemon feeding Waybar, popups &amp; desktop tiles | [Agent setup](apps/server/agent/README.md) |
| [**JetBrains Suite**](apps/jetbrains/README.md) | **14** standalone IntelliJ Platform plugins (Project Map, Minimap, Code Replay, Git Galaxy, Build Monitor, Port Manager &amp; more) | [Download ZIPs](#jetbrains) |
| [**Android**](apps/android/letwidgets/README.md) &amp; [**Wear OS**](apps/wear-os/watchfaces/README.md) | **LetWidgets 4.8** (8 widgets, 10 Material shapes) &amp; **Let Bubble Arcs 1.6** watch face (Pixel Inflate digits, 6 upright Material widgets, 6 color palettes) | [APKs &amp; pairing](#mobile) |
| [**Firefox Add-ons**](apps/firefox/README.md) | **Let Startpage** (shared Focus timer, tasks, 3 search engines) &amp; **Let YouTube** (independent distraction toggles) | [Get extensions](#firefox) |
| [**Monochrome Themes**](#themes) | **7** coordinated dark themes for CLion, RustRover, Zen, Firefox, Telegram, Discord &amp; Spotify | [Browse themes](#themes) |

---

<a id="start-here"></a>
<a id="install"></a>
## Install the Desktop

**Target:** Arch Linux or Arch derivatives · Hyprland with Lua support. Every standalone app, plugin and theme below works independently without installing the desktop. Run as your normal user:

```sh
git clone https://github.com/ra1zzzengpt/Homelet.git
cd Homelet
bash install.sh --dry-run
bash install.sh
```

The [interactive installer](installers/let/README.md) previews every planned change, backs up your existing dotfiles and supports full rollback via `--restore`. Use `bash install.sh --advanced` to select profiles, services and themes. After logging in, press <kbd>Super</kbd> + <kbd>I</kbd> to open **Let Settings**.

[Installer &amp; rollback](installers/let/README.md) · [Manual setup](docs/INSTALL.md) · [Upgrade to v3.1.0](changelog.md#upgrading-to-v310) · [Full desktop guide](dots/hyprland/README.md)

<details>
<summary><b>Already running Let?</b> Update in place without overwriting personal tweaks</summary>

Open **Let Settings → About → Check for updates** to pull the latest stable GitHub release, or run the safe config updater directly from a pulled checkout (prints a timestamped backup path and never overwrites personal bindings or `host.lua`):

```sh
python3 dots/hyprland/apply-material.py --check
python3 dots/hyprland/apply-material.py
```

To enable native OpenGL **Split Gates** / **Caelestia Lock** transitions and `✦` password shapes, build the optional patched Hyprlock renderer (system Hyprlock always remains as an automatic fallback):

```sh
bash dots/hyprland/tools/build-material-lock.sh
```

</details>

---

<a id="the-desktop"></a>
<a id="desktop"></a>
## Desktop · Widgets, Dock &amp; Quick Actions

<p align="center">
  <a href="docs/assets/let-bubble-clock.webp"><img src="docs/assets/let-bubble-clock.webp" width="100%" alt="Pixel Inflate Bubble Clock in Indigo, Plum, Sage and Copper palettes"></a>
</p>

Let builds a living, click-through **Material 3** canvas directly on the Wayland `BOTTOM` layer — transparent surfaces with crisp contours, 12 cohesive color palettes, optional muted video wallpapers, and a live overlay editor to move, scale and rotate widgets per monitor.

[![Desktop widgets gallery across Let palettes](docs/assets/let-widgets.png)](dots/hyprland/README.md)

| Surface | What’s Built In |
| :--- | :--- |
| **Pixel Clocks &amp; Shapes** | **Pixel Inflate Bubble Clock** (custom rounded vector digits `0–9` with transparent overlap cutouts), **Material Analog Clock**, **Calendar**, **Weather**, **Music Player**, **CAVA Equalizer**, plus **22 live &amp; static Material You shapes** (`cookie4..12`, `puffy`, `sunny`, `sparkles`, `bloom`, `orbit`, `clover`, `constellation`, `comet`…). |
| **Telemetry &amp; Dev Tiles** | **CPU**, **GPU** (DRM fdinfo), **GPU Temperature gauge**, **RAM**, **Storage**, **Battery**, **System Uptime**, **Network Traffic &amp; Graphs**, **App Activity**, **GitHub Contributions &amp; Commits**, **GitHub Streak**, **Server Overview** &amp; **Docker Containers**. |
| **Material Application Dock** | Serpantinum-inspired GTK layer-shell &amp; Cairo dock (`dock.py`) tracking pinned and live Hyprland windows with hover magnification, auto-hide and full configuration in **Let Settings**. |
| **Edge-Hover Quick Actions** | Slide out from the screen edge or press <kbd>Super</kbd> + <kbd>N</kbd> (`quick_actions.py`) for instant **Notes**, a freehand **Sketchpad (Draw)**, **Tasks** and a built-in **Calculator** — stored privately in local state. |
| **Daily Shell Tools** | <kbd>Super</kbd> + <kbd>W</kbd> Wallpaper &amp; video picker · <kbd>Super</kbd> + <kbd>Shift</kbd> + <kbd>W</kbd> 12-palette switcher · <kbd>Super</kbd> + <kbd>D</kbd> Fuzzel launcher · <kbd>Super</kbd> + <kbd>C</kbd> Clipboard history with pins &amp; image previews · Kitty, Mako, Hypridle, Hyprlock &amp; matching SDDM theme. |

[All keybinds](dots/hyprland/README.md#keys) · [Desktop backups](dots/hyprland/README.md#desktop-backups) · [Waybar motion &amp; sound](dots/hyprland/README.md#waybar-hover-and-click-feedback) · [Architecture guide](AGENTS.md)

---

<a id="waybar"></a>
## Waybar · Four-Edge Panel &amp; Interactive Popups

![Waybar controls, workspaces, Focus timer and Clips overview](docs/assets/let-controls.svg)

Dock Waybar along **Top**, **Bottom**, **Left** or **Right** directly from **Let Settings → Waybar**. Vertical docking automatically rotates media titles, stacks workspace/weather groups and re-anchors every GTK popup and Fuzzel menu to the active panel edge.

- **Workspace Turn &amp; Modes** — switch between numeric workspaces, live app icons or combined pills, with rotating Material petal icons and tactile CFFI click ripples + Serpantinum click sounds.
- **Live Indicators Right on the Bar:**
  - **Microphone Activity LED (`●`)** — event-driven `pactl subscribe` dot right beside the microphone: **green** while an unmuted app captures audio, **red** when idle or muted (ignoring output monitors like CAVA).
  - **App Activity (`󰔟 3h 25m`)** — Digital Wellbeing hourglass with today’s foreground hours right on the panel; click for hourly heatmaps and weekly breakdowns.
  - **GitHub Counter (` 1.4k`)** — persistent public commit count next to the GitHub button; click for contribution calendars, repos, issues and PRs.
  - **Server Module** — live CPU / RAM / Docker counts with a clean `host:port` hover tooltip; click for the full telemetry dashboard and one-click **WezTerm SSH**.
- **Dedicated Popups:** **7-Day Orbital Weather**, **Turntable Media Player + PipeWire Mixer**, **2-Column Clock / Calendar / Timer / Stopwatch / Focus Hub**, **Split CPU &amp; RAM Telemetry Popups**, **Wi-Fi**, **Bluetooth Pairing**, **Mullvad VPN**, **Logitech G435 3D Battery**, **FIFINE AM8 3D Mic**, **Swipe-to-Dismiss Notification Center** and **Right-Anchored System Drawer**.

<table>
<tr>
<td width="50%" valign="top">
  <a href="docs/assets/let-activity.png"><img src="docs/assets/let-activity.png" width="100%" alt="App Activity dashboard"></a><br>
  <b>App Activity</b><br>
  Hourly &amp; weekly foreground breakdown by app class. Never stores window titles or URLs; can be paused or cleared anytime.
</td>
<td width="50%" valign="top">
  <a href="docs/assets/let-keys.png"><img src="docs/assets/let-keys.png" width="100%" alt="Key Stats dashboard"></a><br>
  <b>Key Stats</b><br>
  Hourly typing cadence and daily streaks without ever recording keystrokes or text.
</td>
</tr>
<tr>
<td width="50%" valign="top">
  <a href="docs/assets/let-network.png"><img src="docs/assets/let-network.png" width="100%" alt="Offline Ethernet World Map"></a><br>
  <b>Offline Ethernet Map</b><br>
  Visualizes recent TCP traffic by country using bundled DB-IP &amp; Natural Earth data completely offline.
</td>
<td width="50%" valign="top">
  <a href="docs/assets/let-3d-peripherals.webp"><img src="docs/assets/let-3d-peripherals.webp" width="100%" alt="Interactive 3D Peripherals"></a><br>
  <b>3D Peripheral Panels</b><br>
  Interactive GLSL previews for Logitech G435 LIGHTSPEED (battery ring + mixer), FIFINE AM8 mic and Attack Shark R5 Ultra mouse.
</td>
</tr>
</table>

<sub>For <b>Logitech G435 LIGHTSPEED</b>, see the <a href="dots/hyprland/README.md#wireless-batteries">optional battery helper and udev rule</a>. Charge readings wait until audio/mic streams close so idle estimates stay accurate.</sub>

---

<a id="displays"></a>
## Displays Studio &amp; Native Lock Screen

### Multi-Monitor Displays Studio (`display_manager.py`)
Open **Let Settings → Displays** for a full-featured visual monitor arranger built on Cairo and `display_settings.lua`:
- **Drag-and-drop with magnetic snap guides** in exact Hyprland logical coordinates (`width / scale` with 90°/270° axis swap).
- **Live green cursor-crossing bridges (`↔` / `↕`)** highlight touching edges where your pointer flows seamlessly between screens, and warn instantly about overlaps or dead gaps.
- **Per-display tuning:** enable/disable (blocking removal of the last active display), resolution &amp; **refresh rate** from real `availableModes`, scale presets (`1×–2×`) + fine spinner, **0° / 90° / 180° / 270° + horizontal flip**, exact `X/Y`, **VRR (0–3)** and **8/10-bit** color depth.
- **15-second safety revert dialog:** every live layout change automatically rolls back if unconfirmed, and never overwrites your personal `host.lua`.

### Native Lock Screen &amp; OpenGL Animations (`material-lock.patch`)
Keep desktop and lock-screen widget layouts completely separate in **Let Settings → Lock screen**, with a **60 fps live preview** right inside Settings:
- **Split Gates (`gates`)** — top and bottom lockscreen halves slide together/apart like curtains with cast shadows, glowing accent rims and a central latch pulse, revealing the live desktop from behind the gates.
- **Caelestia Lock (`lock`)** — faithful to `caelestia-dots/shell`: a rotating `180°` squircle padlock springs from the center and morphs smoothly into the full lock screen (and collapses back into the spinning squircle on unlock).
- **Crossfade (`fade`)** — clean, minimalist transition.
- **Caelestia Password Shapes (`✦`)** — each typed character briefly blooms as a geometric shape before settling into a dot (tracks length/timestamps only — never inspects characters).

---

<a id="settings"></a>
## Let Settings · Unified Control Center

<p align="center">
  <a href="docs/assets/let-settings-v3.webp"><img src="docs/assets/let-settings-v3.webp" width="100%" alt="Let Settings v3 accordion sidebar and live controls"></a>
</p>

Open with <kbd>Super</kbd> + <kbd>I</kbd>. Built as a standalone GTK 3 application (`local.homelet.Settings`) with a **5-category Serpantinum accordion sidebar** (`Desktop`, `System`, `Input`, `Services`, `About`), instant **bilingual EN/RU search**, live animated Cairo service previews, **Keychron Q11** interactive shortcut visualizer, **Attack Shark R5 Ultra** mouse profiles, **Pacman/AUR update center**, **one-click desktop backups** and safe GitHub release updates.

<p align="center">
  <a href="docs/assets/let-services-preview.webp"><img src="docs/assets/let-services-preview.webp" width="100%" alt="Live Cairo studio previews for Server Rack, Weather Atlas and GitHub Matrix"></a>
</p>

<a id="hardware"></a>
## About System · Interactive 3D Hardware

<p align="center">
  <a href="docs/assets/let-models.webp"><img src="docs/assets/let-models.webp" width="100%" alt="Five real-time GLSL 3D hardware models: GPU, CPU, RAM, M.2 SSD and Motherboard"></a>
</p>

Open **Let Settings → About System** to see detected hardware and inspect five interactive 3D illustrations. Click a component badge to change the inspection angle, drag to orbit, scroll to zoom and press <kbd>Home</kbd> to reset.

On the Huawei FLMH-XX with a Core Ultra 7 155H, the [laptop models](dots/hyprland/config/hypr/material/laptop_models.py) show the integrated Arc graphics tile, processor package, logic board, soldered memory and bare NVMe drive. They share one lightweight GLSL 3.30 program. The illustrations are selected locally from hardware information, not synced between machines.

Desktop raymarching shaders: [GPU (MSI Ventus 2X)](dots/hyprland/config/waybar/gpu.frag) · [CPU (LGA 1700)](dots/hyprland/config/waybar/cpu.frag) · [Motherboard](dots/hyprland/config/waybar/mobo.frag) · [RAM](dots/hyprland/config/waybar/ram.frag) · [M.2 NVMe SSD](dots/hyprland/config/waybar/storage.frag)

---

<a id="server"></a>
## Server &amp; Docker Telemetry

<table>
<tr>
<td width="50%" valign="top">
  <a href="docs/assets/let-server.webp"><img src="docs/assets/let-server.webp" width="100%" alt="Waybar Server Telemetry dashboard"></a><br>
  <b>Waybar · Server Dashboard</b><br>
  Live CPU per-core spectrum, RAM, disks, network rates, uptime, top six containers (failing services pinned first) and one-click <b>Open SSH ↗</b> in <b>WezTerm</b> with configurable SSH user &amp; port.
</td>
<td width="50%" valign="top">
  <a href="docs/assets/let-docker.webp"><img src="docs/assets/let-docker.webp" width="100%" alt="Searchable Docker container view"></a><br>
  <b>Waybar · Searchable Docker Tab</b><br>
  Filter every reported container by name, image, Compose service, health state or exposed port — search queries persist across live refreshes.
</td>
</tr>
<tr>
<td width="50%" valign="top">
  <a href="docs/assets/let-tile.webp"><img src="docs/assets/let-tile.webp" width="100%" alt="Desktop Server Overview tile"></a><br>
  <b>Desktop · Server Overview Tile</b><br>
  Isometric 3-tray rack with CPU, RAM and disk meters plus compact health dots for active services.
</td>
<td width="50%" valign="top">
  <a href="docs/assets/let-tile-list.webp"><img src="docs/assets/let-tile-list.webp" width="100%" alt="Desktop Containers paginated tile"></a><br>
  <b>Desktop · Containers Tile</b><br>
  Automatically paginates through your entire container fleet five services at a time with live status badges.
</td>
</tr>
</table>

**Read-only agent:** Deploy the optional [Python stdlib + Docker agent](apps/server/agent/README.md) on your server (`GET`-only API with bearer token auth). Without the agent, Let gracefully falls back to SSH banner reachability. Start from [ssh.example.json](dots/hyprland/config/waybar/ssh.example.json) or configure everything interactively in **Let Settings → Services → Server**.

---

<a id="studio"></a>
## Capture · Screenshot Studio &amp; Let Clips

<table>
<tr>
<td width="54%"><a href="docs/assets/let-studio.png"><img src="docs/assets/let-studio.png" width="100%" alt="Screenshot Studio annotation canvas"></a></td>
<td valign="top">
  <b>Screenshot Studio</b><br><br>
  Press <kbd>Super</kbd> + <kbd>Shift</kbd> + <kbd>S</kbd> to capture a region straight into the editor. Annotate with arrows, shapes, highlights, text labels, crops, palette-matched frames and solid <b>Cover</b> redaction for sensitive data.<br><br>
  <kbd>Ctrl</kbd> + <kbd>C</kbd> copies to clipboard · <kbd>Ctrl</kbd> + <kbd>S</kbd> saves PNG · plain <kbd>Print</kbd> copies a region immediately.
</td>
</tr>
</table>

**[Let Clips](dots/hyprland/README.md#let-clips--screen-recording-and-video-editor)** — start recording and click **● REC** (or press the shortcut again) to open the built-in trimmer: scrub frames, set **I** / **O** cut points, crop, mute audio and export MP4 or GIF while originals stay safe in `Videos/Recordings`.

| Full Focused Display | Selected Region | Open Clip / Include System Audio |
| :--- | :--- | :--- |
| <kbd>Super</kbd> + <kbd>Shift</kbd> + <kbd>R</kbd> or <kbd>Super</kbd> + <kbd>Ctrl</kbd> + <kbd>Print</kbd> | <kbd>Ctrl</kbd> + <kbd>Print</kbd> | <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>Print</kbd> |

---

<a id="jetbrains"></a>
## JetBrains · 14 Standalone Plugins

Install directly via **Settings → Plugins → ⚙ → Install Plugin from Disk…** (pick any ZIP without unpacking). The twelve Let plugins target IntelliJ Platform **2026.2+**; Docker Build and License Header support **2025.3+**. [Full plugin guide &amp; offline builds](apps/jetbrains/README.md).

<table>
<tr>
<td width="50%" valign="top"><a href="docs/assets/let-network.webp"><img src="docs/assets/let-network.webp" width="100%" alt="Let Project Map"></a><br><b>Let Project Map</b><br>Explore up to 6,000 files as a graph or spiral, trace neighbours up to three hops away and export high-res PNGs.</td>
<td width="50%" valign="top"><a href="docs/assets/let-poster.webp"><img src="docs/assets/let-poster.webp" width="100%" alt="Let Code Poster"></a><br><b>Let Code Poster</b><br>Compose curated excerpts from any folder into a crisp 2400 × 3200 portrait code poster.</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="docs/assets/let-snippet.webp"><img src="docs/assets/let-snippet.webp" width="100%" alt="Let Screenshot"></a><br><b>Let Screenshot</b><br>Render clean syntax-highlighted selections stripped of diagnostics and inlay clutter.</td>
<td width="50%" valign="top"><a href="docs/assets/let-card.webp"><img src="docs/assets/let-card.webp" width="100%" alt="Let Commit Cards"></a><br><b>Let Commit Cards</b><br>Turn any Git commit into a shareable 1200 × 630 summary card with diff statistics.</td>
</tr>
</table>

[![Code Replay sample frame · click to watch the commit replay video](apps/jetbrains/code-replay/demo/preview.png)](apps/jetbrains/code-replay/demo/commit-replay.mp4)

**Let Code Replay** reconstructs edits and renders crisp H.264 videos via local FFmpeg — zero screen recording required. Watch demos for a [selection](apps/jetbrains/code-replay/demo/code-replay.mp4), a [project](apps/jetbrains/code-replay/demo/project-replay.mp4) or a [commit](apps/jetbrains/code-replay/demo/commit-replay.mp4).

![Workbench plugins illustration](docs/assets/let-workbench.svg)

| Plugin | Description | Prebuilt Package |
| :--- | :--- | :--- |
| [Let Project Map](apps/jetbrains/project-map/README.md) | Interactive dependency graph &amp; spiral navigator with PNG export. | [ZIP · 2.0.0](apps/jetbrains/project-map/dist/let-project-map-2.0.0.zip) |
| [Let Minimap](apps/jetbrains/minimap/README.md) | VS Code-style code minimap beside the editor with syntax colors, scrolling and markers. | [ZIP · 1.0.0](apps/jetbrains/minimap/dist/let-minimap-1.0.0.zip) |
| [Let Code Poster](apps/jetbrains/code-poster/README.md) | Compose multi-file source code posters. | [ZIP · 1.0.0](apps/jetbrains/code-poster/dist/let-code-poster-1.0.0.zip) |
| [Let Screenshot](apps/jetbrains/screenshot/README.md) | Copy or export clean syntax-highlighted code snippets. | [ZIP · 1.0.0](apps/jetbrains/screenshot/dist/let-screenshot-1.0.0.zip) |
| [Let Code Replay](apps/jetbrains/code-replay/README.md) | Export typing sessions and Git diffs as H.264 MP4s. | [ZIP · 2.3.0](apps/jetbrains/code-replay/dist/let-code-replay-2.3.0.zip) |
| [Let Commit Cards](apps/jetbrains/commit-cards/README.md) | Render 1200 × 630 visual commit cards. | [ZIP · 1.0.0](apps/jetbrains/commit-cards/dist/let-commit-cards-1.0.0.zip) |
| [Let Git Galaxy](apps/jetbrains/git-galaxy/README.md) | Search up to 500 local commits, inspect merges and copy hashes. | [ZIP · 1.0.0](apps/jetbrains/git-galaxy/dist/let-git-galaxy-1.0.0.zip) |
| [Let Project Tree](apps/jetbrains/project-tree/README.md) | Copy directory hierarchies as plain text or Markdown. | [ZIP · 1.0.0](apps/jetbrains/project-tree/dist/let-project-tree-1.0.0.zip) |
| [Let File Size](apps/jetbrains/file-size/README.md) | Inline file sizes and folder totals in the Project tool window. | [ZIP · 1.0.0](apps/jetbrains/file-size/dist/let-file-size-1.0.0.zip) |
| [Let Icons](apps/jetbrains/icons/README.md) | Preserve IDE icon geometry in calm monochrome grayscale. | [ZIP · 2.0.0](apps/jetbrains/icons/dist/let-icons-2.0.0.zip) |
| [Let Port Manager](apps/jetbrains/port-manager/README.md) | Inspect active Linux listening ports, PIDs and working directories via `iproute2`. | [ZIP · 1.0.0](apps/jetbrains/port-manager/dist/let-port-manager-1.0.0.zip) |
| [Let Build Monitor](apps/jetbrains/build-monitor/README.md) | Track and compare the last 100 builds, Gradle/Cargo syncs, warnings and slow stages. | [ZIP · 1.0.2](apps/jetbrains/build-monitor/dist/let-build-monitor-1.0.2.zip) |
| [Docker Build](apps/jetbrains/docker-build/README.md) | Pick a Dockerfile, build its image and optionally push from the IDE. | [ZIP · 1.3.0](apps/jetbrains/docker-build/dist/docker-build-1.3.0.zip) |
| [License Header](apps/jetbrains/license-header/README.md) | Preview and apply license headers with full undo support. | [ZIP · 1.0.0](apps/jetbrains/license-header/dist/license-header-1.0.0.zip) |

---

<a id="mobile"></a>
## Android &amp; Wear OS

<img src="docs/assets/let-mobile.svg" alt="LetWidgets Android showcase: clocks, weather, GitHub, server, streak, Code/Life and Photos" width="100%">

**[LetWidgets 4.8 · Android](apps/android/letwidgets/README.md)** · [Download standalone APK](apps/android/letwidgets/dist/LetWidgets-4.8-standalone.apk)

Built with zero third-party dependencies. Pick from **10 Material shapes**, stretch a digital clock into any grid gap, switch analog dials, cycle two weather cities, rotate a private photo frame, monitor **GitHub + Server** or **GitHub streak**, and toggle **Code / Life** Do Not Disturb without touching media volume.

<a id="on-your-phone-and-watch"></a>
<a id="на-часы-wear-installer-2"></a>
<table>
<tr>
<td width="24%" align="center"><img width="180" src="apps/wear-os/watchfaces/bubble/src/main/res/drawable/preview.png" alt="Let Bubble Arcs Wear OS watch face"></td>
<td>
  <b>Let Bubble Arcs 1.6 · Wear OS 4+</b><br><br>
  Large puffy <b>Pixel Inflate</b> bubble digits (custom 2.8 KB vector TTF) framed by <b>6 upright customizable Material 3 widgets</b> — top &amp; bottom capsules with live progress bars plus side squircles &amp; scalloped badges with progress rings. Includes <b>6 on-watch color palettes</b> and crisp 2 px outlines in Always-On Display.<br><br>
  <a href="apps/wear-os/watchfaces/dist/Let-Bubble-Arcs-1.5.apk">Download latest signed APK (1.5)</a> · <a href="apps/wear-os/watchfaces/README.md">Watch setup &amp; Wear Installer 2</a>
</td>
</tr>
</table>

<details>
<summary><b>Install Let Bubble Arcs with Wear Installer 2</b></summary>

1. Install [Wear Installer 2](https://play.google.com/store/apps/details?id=org.freepoc.wearinstaller2)
   on your Android phone and save the watchface APK to Downloads.
2. Connect the phone and watch to the same Wi-Fi network. Enable developer options
   on the watch, then turn on ADB debugging and wireless debugging.
3. Enter the watch's IP address in Wear Installer 2. Choose **Pair with watch → Enable**.
   On the watch, choose **Pair new device**.
4. Enter the pairing code and pairing port in Wear Installer 2, separated by a
   space, and wait for pairing to complete.
5. Return to the watch's main wireless debugging screen. Set the connection port
   shown beside its IP address — this is different from the pairing port.
6. Choose **Custom APK → Let-Bubble-Arcs-1.5.apk → Install**.
7. Add **Let Bubble Arcs** from the watchface picker, then edit its six complication
   slots. You can turn wireless debugging off afterward.

For later updates, check the current IP and connection port. Pairing is usually
retained. [Wear Installer 2 developer's guide](https://freepoc.org/wear-installer-2-help-page/).

</details>

---

<a id="firefox"></a>
## Firefox · Two Minimal Extensions

<p align="center">
  <img src="docs/assets/let-index.webp" width="65%" alt="Let Startpage new tab with tasks and Focus timer">
  <img src="docs/assets/let-popup.webp" width="30%" alt="Let YouTube distraction toggles">
</p>

| Extension (Firefox 140+) | What It Does | Package |
| :--- | :--- | :--- |
| [Let Startpage](apps/firefox/startpage/README.md) | Clean new-tab hub with clock, 3 search engines, pinned shortcuts, tasks and a 25-minute Focus timer synced across tabs. | [ZIP](apps/firefox/startpage/dist/let-startpage-0.1.0.zip) |
| [Let YouTube](apps/firefox/youtube/README.md) | Independently hide Shorts, recommendations, live chat, comments, end cards and the home feed — or flip one-click Focus mode. | [ZIP](apps/firefox/youtube/dist/let-youtube-1.0.0.zip) |

[Installation guide](apps/firefox/README.md) · Unsigned previews unload on browser restart; neither extension requires a theme.

---

<a id="themes"></a>
## Themes · Seven Monochrome Interfaces

![CLion, RustRover, Zen, Firefox, Telegram, Discord and Spotify themes](docs/assets/let-themes.svg)

| Application | Style Highlights | Distribution |
| :--- | :--- | :--- |
| [CLion](themes/clion/README.md) | Graphite Islands UI with calibrated syntax &amp; diagnostic accents. | [Theme &amp; scheme](themes/clion/dist/) |
| [RustRover](themes/rustrover/README.md) | Matching dark IDE chrome and Rust-tuned editor palette. | [Theme &amp; scheme](themes/rustrover/dist/) |
| [Zen Browser](themes/zen/README.md) | Monochrome browser chrome plus optional styles for Google, GitHub, YouTube &amp; ChatGPT. | [ZIP](themes/zen/dist/Monochrome-Dark-Zen.zip) |
| [Firefox](themes/firefox/README.md) | Monochrome browser chrome and matching site stylesheets. | [ZIP](themes/firefox/dist/Monochrome-Dark-Firefox.zip) |
| [Telegram](themes/telegram/README.md) | Coordinated chat surfaces and message bubbles for Desktop &amp; Android. | [Palettes &amp; themes](themes/telegram/dist/) |
| [Discord](themes/discord/README.md) | Standalone monochrome CSS theme for Vencord &amp; Vesktop. | [CSS](themes/discord/dist/Let.theme.css) |
| [Spotify](themes/spotify/README.md) | Spicetify theme with rounded cards, silver controls and full-color album covers. | [ZIP](themes/spotify/dist/Let-Spicetify.zip) |

---

<a id="source"></a>
## Repository Map, Builds &amp; Maintenance

| Directory | Contents &amp; Entry Points |
| :--- | :--- |
| [dots/hyprland](dots/hyprland/) | [Desktop configs](dots/hyprland/config/) · [Native lock &amp; Waybar C/C++ tools](dots/hyprland/tools/) · [Update manifest](dots/hyprland/material-update.json) · [Tests](dots/hyprland/tests/) |
| [apps](apps/) | [JetBrains builder](apps/jetbrains/build.py) · [Firefox builder](apps/firefox/build.py) · [Android](apps/android/letwidgets/) · [Wear OS](apps/wear-os/watchfaces/) · [Server agent &amp; tests](apps/server/agent/tests/) |
| [themes](themes/) | [Rebuild all seven themes](scripts/build-themes.py) |
| [installers/let](installers/let/) | [Shell wizard](install.sh) · [Python CLI](let.py) · [Example JSON plan](installers/let/example-plan.json) · [Rollback guide](installers/let/README.md) |
| [scripts](scripts/) &amp; [workflows](.github/workflows/) | [Repo integrity checker](scripts/check.py) · [Release guide](docs/RELEASING.md) |
| [docs](docs/) | [Repository overview](docs/REPOSITORY.md) · [Development &amp; testing](docs/DEVELOPMENT.md) · [Contributing](CONTRIBUTING.md) · [Changelog](changelog.md) · [v3.1.0 notes](changelog.md#v310) |

<sub>Preview notes: GTK panels, Displays Studio, Lock modes and browser previews are rendered with sample data directly from the shipped Cairo/GLSL code. Open any image at full size to inspect details.</sub>

## Inspiration &amp; Credits

- **[Serpantinum](https://github.com/ilyamiro/serpantinum)** by **Illia Miroshnichenko** inspired the turntable media player, orbital weather, Application Dock, Quick Actions drawer and App Activity hourly view. The two bundled click sounds come from Serpantinum: [sources &amp; hashes](dots/hyprland/config/waybar/SERPANTINUM-SOURCES.txt) · [AGPL-3.0-or-later](dots/hyprland/config/waybar/SERPANTINUM-LICENSE.md).
- **[Caelestia Shell](https://github.com/caelestia-dots/shell)** inspired the rotating squircle-to-fullscreen lock transition and `✦` password character shapes.
- **Design &amp; Data:** [Material 3](https://m3.material.io/), Google Pixel, [end-4’s Hyprland dots](https://github.com/end-4/dots-hyprland), [Open-Meteo](https://open-meteo.com/), [DB-IP](https://db-ip.com/) and [Natural Earth](https://www.naturalearthdata.com/) ([network data notices](dots/hyprland/config/waybar/NETWORK-SOURCES.txt)).
- **Licensing:** the [Hyprland desktop](dots/hyprland/LICENSE) is MIT-licensed; bundled fonts, shaders, sounds and standalone apps carry their own licenses.

<p align="center"><sub>✦　<a href="#desktop">Back to top</a>　·　<a href="changelog.md">Release notes</a>　·　<a href="dots/hyprland/README.md">Desktop guide</a>　✦</sub></p>
