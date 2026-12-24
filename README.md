<p align="center"><img src="docs/assets/let-hero.svg" width="100%" alt="Let · Arch Linux and Hyprland"></p>

# Let

**A Hyprland desktop for Arch Linux, plus tools you can install on their own.** Start with the desktop, or pick a plugin, widget, watch face, extension or theme. The apps below do not require a Linux desktop installation.

[Install](#install) · [Desktop](#desktop) · [Hardware](#hardware) · [Server](#server) · [Capture](#studio) · [JetBrains](#jetbrains) · [Android & Wear OS](#mobile) · [Firefox](#firefox) · [Themes](#themes) · [Source & tools](#source)

<table>
<tr>
<td width="50%" valign="top"><a href="docs/assets/let-weather.webp"><img src="docs/assets/let-weather.webp" width="100%" alt="Weather · a day at a time"></a><br><b>Weather · a day at a time</b><br>Select a date to see its forecast, sunrise and sunset. Browse six hours at a time, with temperature and rain probability for each hour.</td>
<td width="50%" valign="top"><a href="docs/assets/let-music.webp"><img src="docs/assets/let-music.webp" width="100%" alt="Music · a record that follows playback"></a><br><b>Music · a record that follows playback</b><br>Album artwork spins on the turntable. Seek along the wave, view the output spectrum, switch devices or adjust an app’s volume. Lyrics appear when the player supplies them.</td>
</tr>
</table>

| Pick a component | What’s included | Start here |
| :--- | :--- | :--- |
| [Desktop](dots/hyprland/README.md) | Hyprland, Waybar, Let Settings, widgets, lock screen, Screenshot Studio and Let Clips | [Install & restore](installers/let/README.md) |
| [Server](apps/server/agent/README.md) | Read-only host and Docker telemetry for the desktop | [Agent setup](apps/server/agent/README.md) |
| [JetBrains](apps/jetbrains/README.md) | 13 independent plugins for navigation, Git, builds and sharing code | [Choose a ZIP](#jetbrains) |
| [Android](apps/android/letwidgets/README.md) · [Wear OS](apps/wear-os/watchfaces/README.md) | 8 home screen widgets and one watch face with 6 complication slots | [APKs & pairing](#mobile) |
| [Firefox](apps/firefox/README.md) | 2 extensions for new tabs and YouTube | [Try the extensions](#firefox) |
| [Themes](#themes) | 7 monochrome themes for editors, browsers, chat and music | [Choose an app](#themes) |

<a id="start-here"></a>
<a id="install"></a>
## Install the desktop

**Arch Linux or an Arch derivative · Hyprland with Lua support.** The quick install sets up the desktop. The apps, plugins and themes below can also be installed separately. Run as your normal user.

```sh
git clone https://github.com/ra1zzzengpt/Homelet.git
cd Homelet
bash install.sh --dry-run
bash install.sh
```

The [installer](installers/let/README.md) previews the plan and backs up existing configuration. Use `bash install.sh --advanced` to pick profiles, services and themes. After login, open **Let Settings** with <kbd>Super</kbd> + <kbd>I</kbd>.

[Installer & rollback](installers/let/README.md)　·　[Manual setup](docs/INSTALL.md)　·　[Upgrade to v3.1.0](changelog.md#upgrading-to-v310)　·　[Desktop guide](dots/hyprland/README.md)

<details><summary><b>Already using Let?</b> Update the desktop without reinstalling</summary>

Open **Let Settings → About → Check for updates** for the latest stable GitHub release. Alternatively, run these commands from the updated repository. Check for local edits first. The second command applies changes and prints the backup location. [Packages, IDE plugins and browser themes](changelog.md#upgrading-to-v310) update separately.

```sh
python3 dots/hyprland/apply-material.py --check
python3 dots/hyprland/apply-material.py
```

For custom password shapes and animated lock transitions, build the optional renderer with `bash dots/hyprland/tools/build-material-lock.sh`. System Hyprlock remains the fallback.

</details>

<a id="the-desktop"></a>
<a id="desktop"></a>
## Desktop · from login to lock screen

[![Clocks, weather, temperatures and traffic in different Let palettes](docs/assets/let-widgets.png)](dots/hyprland/README.md)

Open **Let Settings** with <kbd>Super</kbd> + <kbd>I</kbd>. Arrange Waybar modules, change the scale of each monitor, search in English or Russian and assign shortcuts. Desktop and lock-screen layouts are separate, so you can keep private information off the lock screen.

![Let Settings and desktop preferences](docs/assets/let-settings-v3.webp)

| Where | What you can put there |
| :--- | :--- |
| Desktop widgets | Analog, digital and bubble clocks, calendar, weather, cover art, music controls, equalizer, user profile and 22 decorative shapes. Move, resize and rotate per monitor. |
| System widgets | CPU, GPU, GPU temperature, RAM, storage, battery, uptime, network rates and traffic graphs. |
| Developer widgets | App Activity, GitHub contributions, latest commits, streaks and a [server overview](#server). |
| Lock screen | Clock, date, user, keyboard layout and password indicator. The [optional renderer](dots/hyprland/tools/build-material-lock.sh) adds shapes and transitions. |
| Appearance | <kbd>Super</kbd> + <kbd>W</kbd> opens wallpapers and favorites. Add <kbd>Shift</kbd> for the palette picker. Muted video wallpapers are optional. |
| Daily tools | <kbd>Super</kbd> + <kbd>D</kbd> opens Fuzzel. <kbd>Super</kbd> + <kbd>C</kbd> opens clipboard history with pins and image previews. Kitty, Mako, Hypridle, Hyprlock and an optional SDDM theme are included. |

[All bindings](dots/hyprland/README.md#keys) · [Write a widget](AGENT.md) · [Desktop backups](dots/hyprland/README.md#desktop-backups) · [Waybar feedback](dots/hyprland/README.md#waybar-hover-and-click-feedback)

### Waybar panels

![Illustration of the bar, shortcuts, Focus timer and Clips timeline](docs/assets/let-controls.svg)

- **Clock & Focus** — start a 15, 25 or 50 minute session with quiet notifications, or use the analog clock, timer and stopwatch.
- **[Notification Center](dots/hyprland/README.md#notification-center)** — open the bell or System drawer, then swipe a card sideways to dismiss it. Clearing both views leaves Mako’s stored history intact.
- **Connections & sound** — choose Wi-Fi, inspect VPN status, pair Bluetooth devices, check batteries, mix apps and select an output. Brightness and power profiles live in the system controls.
- **Workspaces & development** — start a workspace layout, check GitHub activity, open repositories, issues and pull requests, or check for Pacman and AUR updates in Settings.

<table>
<tr>
<td width="50%" valign="top"><a href="docs/assets/let-activity.png"><img src="docs/assets/let-activity.png" width="100%" alt="App Activity"></a><br><b>App Activity</b><br>Compare foreground time by app class, day or week. Window titles and URLs are not stored.</td>
<td width="50%" valign="top"><a href="docs/assets/let-keys.png"><img src="docs/assets/let-keys.png" width="100%" alt="Key Stats"></a><br><b>Key Stats</b><br>See hourly totals and streaks, not the keys or text. Both histories can be paused or cleared.</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="docs/assets/let-network.png"><img src="docs/assets/let-network.png" width="100%" alt="Ethernet Map"></a><br><b>Ethernet Map</b><br>Recent TCP transfers by estimated country. Lookups are offline; the map does not trace routes.</td>
<td width="50%" valign="top"><a href="docs/assets/let-3d-peripherals.webp"><img src="docs/assets/let-3d-peripherals.webp" width="100%" alt="Peripheral previews"></a><br><b>Peripheral previews</b><br>Inspect the headset, microphone and mouse. The G435 panel combines a turntable, battery ring and playback mixer.</td>
</tr>
</table>

For **Logitech G435 LIGHTSPEED**, see the [optional battery helper and USB rule](dots/hyprland/README.md#wireless-batteries). Charge estimates wait for playback and microphone streams to close. A dash means unknown, not empty.

<a id="hardware"></a>
## About System · inspect the hardware

[![Reference models: graphics card, processor lid, memory, M.2 SSD, motherboard and processor contacts](docs/assets/let-models.webp)](dots/hyprland/config/hypr/material/system_overview.py)

Open **Let Settings → About System**. Select a part to highlight it and move to its inspection angle. Try **CPU → LGA pads** to flip the package over, or **GPU → DP / HDMI** to see the bracket. Drag to rotate, scroll to zoom and press <kbd>Home</kbd> to reset.

The five models are illustrations, not scans of your computer. System readings describe your own hardware. Explore the shaders: [GPU](dots/hyprland/config/waybar/gpu.frag) · [CPU](dots/hyprland/config/waybar/cpu.frag) · [Board](dots/hyprland/config/waybar/mobo.frag) · [RAM](dots/hyprland/config/waybar/ram.frag) · [M.2](dots/hyprland/config/waybar/storage.frag).

<a id="server"></a>
## Server · one host, three views

<table>
<tr>
<td width="50%" valign="top"><a href="docs/assets/let-server.webp"><img src="docs/assets/let-server.webp" width="100%" alt="Waybar · Server overview"></a><br><b>Waybar · Server overview</b><br>See CPU, RAM, disk, uptime and traffic alongside six containers. Failing services come first. Select a name to inspect it.</td>
<td width="50%" valign="top"><a href="docs/assets/let-docker.webp"><img src="docs/assets/let-docker.webp" width="100%" alt="Waybar · Docker"></a><br><b>Waybar · Docker</b><br>Search every container reported by the agent by name, image, Compose service, state or port. The query survives refreshes.</td>
</tr>
</table>

<table>
<tr>
<td width="50%" valign="top"><a href="docs/assets/let-tile.webp"><img src="docs/assets/let-tile.webp" width="100%" alt="Server rack, usage meters and four service indicators"></a><br><b>Desktop · Server overview</b><br>The rack shows CPU, RAM and disk usage. A filled dot marks a running service, a ring marks an inactive one and an exclamation point flags a problem.</td>
<td width="50%" valign="top"><a href="docs/assets/let-tile-list.webp"><img src="docs/assets/let-tile-list.webp" width="100%" alt="Five container names with health and status details"></a><br><b>Desktop · Containers</b><br>Follow the full list five services at a time. Pages rotate automatically as the widget refreshes.</td>
</tr>
</table>

**Data source** · Run the optional [Python / Docker agent](apps/server/agent/README.md) on a trusted network. Its API is read-only. Without it, Let can still check SSH reachability. Start with the [sample configuration](dots/hyprland/config/waybar/ssh.example.json) and keep real credentials outside Git.

<a id="studio"></a>
## Capture · screenshots and recordings

<table><tr><td width="53%"><a href="docs/assets/let-studio.png"><img src="docs/assets/let-studio.png" alt="Screenshot Studio with an arrow and a circle inside a lavender frame"></a></td><td>
<b>Screenshot Studio</b><br><br>
<kbd>Super</kbd> + <kbd>Shift</kbd> + <kbd>S</kbd> selects a region. Draw, highlight, label, crop or frame in the current palette. Use <b>Cover</b> instead of blur for sensitive text.<br><br>
<kbd>Ctrl</kbd> + <kbd>C</kbd> copies the result. <kbd>Ctrl</kbd> + <kbd>S</kbd> writes a PNG. Plain <kbd>Print</kbd> copies a region without opening Studio.
</td></tr></table>

**[Let Clips](dots/hyprland/README.md#let-clips--screen-recording-and-video-editor)**　·　Press again or click **● REC** to stop and edit. Scrub, set **I** / **O** points, crop, mute and export MP4 or GIF. Original recordings stay in `Videos/Recordings`.

| Focused display | Selected region | Open a clip / include system sound |
| :--- | :--- | :--- |
| <kbd>Super</kbd> + <kbd>Shift</kbd> + <kbd>R</kbd> or <kbd>Super</kbd> + <kbd>Ctrl</kbd> + <kbd>Print</kbd> | <kbd>Ctrl</kbd> + <kbd>Print</kbd> | <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>Print</kbd> |

<a id="jetbrains"></a>
## JetBrains · 13 independent plugins

Choose **Settings → Plugins → ⚙ → Install Plugin from Disk…** and select a ZIP without unpacking it. The eleven Let plugins require IntelliJ Platform **2026.2+**. Docker Build and License Header support **2025.3+**. [Installation and offline builds](apps/jetbrains/README.md).

<table>
<tr>
<td width="50%" valign="top"><a href="docs/assets/let-network.webp"><img src="docs/assets/let-network.webp" width="100%" alt="Project Map"></a><br><b>Project Map</b><br>Explore up to 6,000 files as a graph or spiral, or follow a file’s neighbours up to three hops away.</td>
<td width="50%" valign="top"><a href="docs/assets/let-poster.webp"><img src="docs/assets/let-poster.webp" width="100%" alt="Code Poster"></a><br><b>Code Poster</b><br>Review excerpts from a folder and export a 2400 × 3200 poster.</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="docs/assets/let-snippet.webp"><img src="docs/assets/let-snippet.webp" width="100%" alt="Screenshot"></a><br><b>Screenshot</b><br>Render the editor selection without diagnostics or inlay hints.</td>
<td width="50%" valign="top"><a href="docs/assets/let-card.webp"><img src="docs/assets/let-card.webp" width="100%" alt="Commit Cards"></a><br><b>Commit Cards</b><br>Turn one commit into a shareable image with local change counts.</td>
</tr>
</table>

[![Code Replay sample frame · click to open the commit demo](apps/jetbrains/code-replay/demo/preview.png)](apps/jetbrains/code-replay/demo/commit-replay.mp4)

**Code Replay** reconstructs edits and exports H.264 with local FFmpeg, without recording your keyboard or display. Watch a [selection](apps/jetbrains/code-replay/demo/code-replay.mp4), a [project](apps/jetbrains/code-replay/demo/project-replay.mp4) or a [commit](apps/jetbrains/code-replay/demo/commit-replay.mp4).

![Illustration of the Project tree, Markdown export, Docker Build and License Header](docs/assets/let-workbench.svg)

| Plugin | What it does | Package |
| :--- | :--- | :--- |
| [Let Project Map](apps/jetbrains/project-map/README.md) | Navigate a code graph and export PNGs. | [ZIP · 2.0.0](apps/jetbrains/project-map/dist/let-project-map-2.0.0.zip) |
| [Let Code Poster](apps/jetbrains/code-poster/README.md) | Compose a portrait poster from source files. | [ZIP · 1.0.0](apps/jetbrains/code-poster/dist/let-code-poster-1.0.0.zip) |
| [Let Screenshot](apps/jetbrains/screenshot/README.md) | Copy or save a syntax-highlighted selection. | [ZIP · 1.0.0](apps/jetbrains/screenshot/dist/let-screenshot-1.0.0.zip) |
| [Let Code Replay](apps/jetbrains/code-replay/README.md) | Export typing and Git changes as MP4. | [ZIP · 2.3.0](apps/jetbrains/code-replay/dist/let-code-replay-2.3.0.zip) |
| [Let Commit Cards](apps/jetbrains/commit-cards/README.md) | Render a 1200 × 630 commit summary. | [ZIP · 1.0.0](apps/jetbrains/commit-cards/dist/let-commit-cards-1.0.0.zip) |
| [Let Git Galaxy](apps/jetbrains/git-galaxy/README.md) | Search up to 500 local commits, inspect merges and copy hashes. | [ZIP · 1.0.0](apps/jetbrains/git-galaxy/dist/let-git-galaxy-1.0.0.zip) |
| [Let Project Tree](apps/jetbrains/project-tree/README.md) | Copy a folder hierarchy as text or Markdown. | [ZIP · 1.0.0](apps/jetbrains/project-tree/dist/let-project-tree-1.0.0.zip) |
| [Let File Size](apps/jetbrains/file-size/README.md) | Display file sizes and folder totals in the Project view. | [ZIP · 1.0.0](apps/jetbrains/file-size/dist/let-file-size-1.0.0.zip) |
| [Let Icons](apps/jetbrains/icons/README.md) | Keep the IDE’s icon shapes in grayscale. | [ZIP · 2.0.0](apps/jetbrains/icons/dist/let-icons-2.0.0.zip) |
| [Let Port Manager](apps/jetbrains/port-manager/README.md) | Inspect local ports, PIDs and working directories on Linux with iproute2. | [ZIP · 1.0.0](apps/jetbrains/port-manager/dist/let-port-manager-1.0.0.zip) |
| [Let Build Monitor](apps/jetbrains/build-monitor/README.md) | Compare the last 100 IDE builds and syncs, warnings and slow stages. | [ZIP · 1.0.2](apps/jetbrains/build-monitor/dist/let-build-monitor-1.0.2.zip) |
| [Docker Build](apps/jetbrains/docker-build/README.md) | Choose a Dockerfile, build its image and optionally push it. | [ZIP · 1.3.0](apps/jetbrains/docker-build/dist/docker-build-1.3.0.zip) |
| [License Header](apps/jetbrains/license-header/README.md) | Preview and apply license headers with undo. | [ZIP · 1.0.0](apps/jetbrains/license-header/dist/license-header-1.0.0.zip) |

<a id="mobile"></a>
## Android & Wear OS

<img src="docs/assets/let-mobile.svg" alt="LetWidgets illustration · Stretch clock, analog clock, weather, GitHub activity, server status, streak, Code/Life and Photos" width="100%">

**[LetWidgets 4.8 · Android](apps/android/letwidgets/README.md)**　·　[Download standalone APK](apps/android/letwidgets/dist/LetWidgets-4.8-standalone.apk)

Choose from ten shapes. Stretch a digital clock to fit a gap, switch analog faces or tap through two cities. Give Photos a shape and rotate a private album. Choose **GitHub + Server**, **Contributions** or **GitHub streak** for your activity. **Code / Life** toggles a Do Not Disturb rule without changing media volume.

<a id="on-your-phone-and-watch"></a>
<a id="на-часы-wear-installer-2"></a>
<table><tr><td width="24%" align="center"><img width="180" src="apps/wear-os/watchfaces/bubble/src/main/res/drawable/preview.png" alt="Let Bubble Arcs watch face"></td><td>
<b>Let Bubble Arcs 1.5 · Wear OS 4+</b><br><br>Large tilted digits between four curved complications and two side slots. Thin outlines keep all six visible in always-on mode.<br><br>
<a href="apps/wear-os/watchfaces/dist/Let-Bubble-Arcs-1.5.apk">Download APK</a>　·　<a href="apps/wear-os/watchfaces/README.md">Watch setup &amp; Wear Installer 2</a>
</td></tr></table>

<details>
<summary><b>Install a watchface with Wear Installer 2</b></summary>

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

<a id="firefox"></a>
## Firefox · two extensions

<p align="center"><img src="docs/assets/let-index.webp" width="65%" alt="Let Startpage with tasks and a Focus timer">　<img src="docs/assets/let-popup.webp" width="30%" alt="Let YouTube switches for Shorts, comments and recommendations"></p>

| Firefox 140+ | What changes | Download |
| :--- | :--- | :--- |
| [Let Startpage](apps/firefox/startpage/README.md) | New tab with a clock, three search engines, shortcuts, tasks and a 25-minute timer shared across tabs. | [ZIP](apps/firefox/startpage/dist/let-startpage-0.1.0.zip) |
| [Let YouTube](apps/firefox/youtube/README.md) | Hide Shorts, recommendations, chat, comments, end cards and the home feed independently, or use Focus. | [ZIP](apps/firefox/youtube/dist/let-youtube-1.0.0.zip) |

[Temporary installation](apps/firefox/README.md) · Unsigned previews unload on restart. Neither extension requires a theme.

<a id="themes"></a>
## Themes · seven monochrome interfaces

![Illustrations of the CLion, RustRover, Zen, Firefox, Telegram, Discord and Spotify themes](docs/assets/let-themes.svg)

| Setup | Preview details | Files |
| :--- | :--- | :--- |
| [CLion](themes/clion/README.md) | Graphite Islands with syntax and diagnostic colors. | [Theme & editor scheme](themes/clion/dist/) |
| [RustRover](themes/rustrover/README.md) | Dark IDE chrome and a matching editor scheme. | [Theme & editor scheme](themes/rustrover/dist/) |
| [Zen](themes/zen/README.md) | Browser chrome and separate styles for Google, GitHub, YouTube and ChatGPT. | [ZIP](themes/zen/dist/Monochrome-Dark-Zen.zip) |
| [Firefox](themes/firefox/README.md) | Monochrome browser chrome and site styles. | [ZIP](themes/firefox/dist/Monochrome-Dark-Firefox.zip) |
| [Telegram](themes/telegram/README.md) | Chat backgrounds and bubbles for desktop and Android. | [Palettes & themes](themes/telegram/dist/) |
| [Discord](themes/discord/README.md) | Standalone stylesheet for Vencord and Vesktop. | [CSS](themes/discord/dist/Let.theme.css) |
| [Spotify](themes/spotify/README.md) | Spicetify palette with rounded cards, silver controls and full-color artwork. | [ZIP](themes/spotify/dist/Let-Spicetify.zip) |

<a id="source"></a>
## Source, builds & maintenance

| Path | Where to start |
| :--- | :--- |
| [dots/hyprland](dots/hyprland/) | [Desktop configs](dots/hyprland/config/) · [Widget and lock-screen tools](dots/hyprland/tools/) · [Update manifest](dots/hyprland/material-update.json) · [Tests](dots/hyprland/tests/) |
| [apps](apps/) | [JetBrains builder](apps/jetbrains/build.py) · [Firefox builder](apps/firefox/build.py) · [Android](apps/android/letwidgets/) · [Wear OS](apps/wear-os/watchfaces/) · [Server tests](apps/server/agent/tests/) |
| [themes](themes/) | [Build the seven distributions](scripts/build-themes.py) |
| [installers/let](installers/let/) | [Shell launcher](install.sh) · [Python launcher](let.py) · [Example plan](installers/let/example-plan.json) · [Rollback guide](installers/let/README.md) |
| [scripts](scripts/) · [workflows](.github/workflows/) | [Integrity checks](scripts/check.py) · [Release guide](docs/RELEASING.md) |
| [docs](docs/) | [Repository map](docs/REPOSITORY.md) · [Development & tests](docs/DEVELOPMENT.md) · [Contributing](CONTRIBUTING.md) · [Release notes](changelog.md) · [v3.1.0](changelog.md#v310) |

<sub>Gallery notes: GTK panels and browser previews use sample data. Hardware images use the bundled shaders. The controls, workbench, Android and theme strips are illustrations. Open any paired preview at full size for details.</sub>

## Inspiration & credits

**[Serpantinum](https://github.com/ilyamiro/serpantinum)** by **Illia Miroshnichenko** inspired the music turntable, weather layout and the day-by-hour view in App Activity. Let adapts those ideas to its own GTK and Cairo panels. The two bundled click sounds come directly from Serpantinum: [original sources and hashes](dots/hyprland/config/waybar/SERPANTINUM-SOURCES.txt) · [AGPL-3.0-or-later](dots/hyprland/config/waybar/SERPANTINUM-LICENSE.md).

- **Design:** [Material 3](https://m3.material.io/), Pixel and [end-4's Hyprland dots](https://github.com/end-4/dots-hyprland).
- **Data:** weather from [Open-Meteo](https://open-meteo.com/), IP geolocation by [DB-IP](https://db-ip.com/) and maps made with [Natural Earth](https://www.naturalearthdata.com/). [Network data notices](dots/hyprland/config/waybar/NETWORK-SOURCES.txt).
- **Licensing:** the [desktop license](dots/hyprland/LICENSE) is MIT. Bundled assets, fonts and other components have their own terms. There is no single license for the whole collection.

<p align="center"><sub>✦　<a href="#the-desktop">Back to the gallery</a>　·　<a href="changelog.md">Release notes</a>　✦</sub></p>
