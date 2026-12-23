<p align="center">
  <img src="docs/assets/let-hero.svg" alt="Let 3.1.0 · Make yourself at home. Arch Linux and Hyprland." width="100%">
</p>

<h1 align="center">Let · A personal desktop for Hyprland</h1>

<p align="center">
  Arrange a clock on one screen and a traffic graph on the other.<br>
  Map the project in your IDE. Record a walkthrough with <kbd>Super</kbd> + <kbd>Shift</kbd> + <kbd>R</kbd>.
</p>
<p align="center">
  <a href="#install"><b>Install</b></a>　✦　<a href="#desktop">Desktop</a>　✦　<a href="#studio">Capture</a>　✦　<a href="#jetbrains">JetBrains</a>　✦　<a href="#mobile">Android &amp; Wear OS</a>　✦　<a href="#firefox">Firefox</a>　✦　<a href="#themes">Themes</a>
</p>

<a href="dots/hyprland/README.md"><img src="docs/assets/let-widgets.png" width="100%" alt="Lavender clock, Ocean weather, Copper temperature gauge and Lagoon network bars"></a>

<p align="center"><sub>One desktop · 13 independent IDE plugins · 8 Android widgets · 1 watch face · 2 Firefox extensions · 7 themes</sub></p>

**[What's new in v3.1.0](changelog.md#v310)**　·　Explore a file’s neighbours in [Project Map 2.0](apps/jetbrains/project-map/README.md), follow merges in [Git Galaxy](apps/jetbrains/git-galaxy/README.md), inspect [local ports](apps/jetbrains/port-manager/README.md) and [track build times](apps/jetbrains/build-monitor/README.md). On the desktop, swipe notifications away in either drawer.

<a id="start-here"></a>
<a id="install"></a>
## Start here

**Arch Linux or an Arch derivative · Hyprland with Lua support.** The quick install sets up the desktop. The apps, plugins and themes below can also be installed separately. Run as your normal user.

```sh
git clone https://github.com/ra1zzzengpt/Homelet.git
cd Homelet
bash install.sh --dry-run
bash install.sh
```

The installer previews the plan and backs up existing configuration. Use `bash install.sh --advanced` to pick profiles, services and themes. After login, open **Let Settings** with <kbd>Super</kbd> + <kbd>I</kbd>.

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
## 01　·　At your desk

<img src="docs/assets/let-controls.svg" alt="Illustration of Waybar, the shortcut picker, Focus dial, Clips timeline and a server card with sample values" width="100%">

**Notifications.** Click the power button for System or the bell for [Notification Center](dots/hyprland/README.md#notification-center). Drag a card sideways, swipe with two fingers or click its **×**. **Clear all** clears both views without deleting Mako’s stored history. The **×** at the top right closes the panel.

**Waybar.** App Activity has a pulse icon. Key Stats stays unfilled at rest, and the VPN and headset backgrounds reflect connection status. Click the clock to see its digits roll, or turn off [click animations](dots/hyprland/README.md#waybar-hover-and-click-feedback) in Settings.

**Shortcuts.** Pick one of 29 Let tools in **Settings → Shortcuts**. Choose the modifiers and a key, then save. The picker fills in the command for you. Custom commands still work.

**Wireless batteries.** Look for the headphones beside Bluetooth. Hover for individual readings, timestamps or a reason for missing data. BlueZ and kernel device batteries work out of the box. With a **Logitech G435 LIGHTSPEED** receiver, click for a centered panel with a rotating 3D headset, battery ring, playback mixer and output shortcut. For charge estimates, install the optional [helper and USB rule](dots/hyprland/README.md#wireless-batteries) and reconnect it. Let waits for playback and microphone streams to close before estimating charge. A dash means unknown, not empty.

**Focus.** Open the clock for a 15, 25 or 50 minute session. Mako keeps popups quiet until the break. The same panel has an analog clock, a timer and a stopwatch. The bell opens Notification Center.

<table>
<tr><td width="50%"><a href="docs/assets/let-activity.png"><img src="docs/assets/let-activity.png" alt="Sage · a week of foreground time by application"></a></td><td width="50%"><a href="docs/assets/let-keys.png"><img src="docs/assets/let-keys.png" alt="Lavender · hourly key counts, records and streak"></a></td></tr>
<tr><td><b>App Activity</b><br>Filter by app, open a day or compare weeks. The local history stores foreground time by app class, not window titles or URLs.</td><td><b>Key Stats</b><br>Find your busiest hour or longest streak. Only hourly totals persist, never the keys or text. Both dashboards can be paused and cleared.</td></tr>
<tr><td><a href="docs/assets/let-network.png"><img src="docs/assets/let-network.png" alt="Estimated countries of recent TCP connections"></a></td><td><a href="docs/assets/settings.png"><img src="docs/assets/settings.png" alt="Earlier Sage preview of the Let Settings appearance page"></a></td></tr>
<tr><td><b>Ethernet Map</b><br>Watch recent TCP transfers light up a dotted map. Country estimates are offline, not route traces. LARP simulates traffic for a demo. Wi-Fi still opens the network picker.</td><td><b>Let Settings</b><br>Drag Waybar modules, scale each display, change shortcuts, import click sounds and search in English or Russian. Check Pacman and AUR updates or back up desktop preferences.</td></tr>
</table>

### Build your own layout

| Open | What you'll find |
| :--- | :--- |
| <kbd>Super</kbd> + <kbd>I</kbd> → **Desktop widgets** | Analog and bubble clocks, calendar, weather, music with local artwork, equalizer and animated shapes. Move, resize and rotate them per monitor. |
| **System widgets** | CPU, GPU, GPU temperature, memory, storage, battery, uptime dial, network rates and mirrored traffic graphs. |
| **Developer widgets** | App Activity, GitHub calendar, recent commits and streak. The GitHub panel also links to repositories, pull requests and issues. |
| **[Server agent](apps/server/agent/README.md)** | Pair the optional read-only Python/Docker agent for host metrics, traffic and containers. Keep it on a trusted network. Basic SSH reachability works without the agent. |
| **Lock screen** | A separate widget layout with date, user, keyboard layout and password indicator. Choose which information stays visible when locked. |
| <kbd>Super</kbd> + <kbd>W</kbd> / <kbd>Super</kbd> + <kbd>Shift</kbd> + <kbd>W</kbd> | Browse local wallpapers and favorites or choose from 12 palettes. Muted video wallpaper is optional in Appearance. |
| <kbd>Super</kbd> + <kbd>D</kbd> / <kbd>Super</kbd> + <kbd>C</kbd> | Search apps or browse clipboard history with image previews, pins and deletion. |
| **Waybar** | Switch workspaces, arrange a development session, control music, mix app volumes, select outputs, pair devices, inspect VPN status, change brightness and power profiles. |

[All bindings](dots/hyprland/README.md#keys)　·　[Write a widget](AGENT.md)　·　[Desktop backups](dots/hyprland/README.md#desktop-backups)

<a id="studio"></a>
## 02　·　Capture, mark up, share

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
## 03　·　Inside JetBrains

[Thirteen independent downloads](apps/jetbrains/README.md)　·　Install the ZIP as-is via **Settings → Plugins → ⚙ → Install Plugin from Disk…**. The eleven Let plugins target **2026.2+**. Docker Build and License Header support **2025.3+**.

<table>
<tr><td width="65%"><a href="docs/assets/let-network.webp"><img src="docs/assets/let-network.webp" alt="Project Map · global graph of the Let repository"></a><br><br>
<b><a href="apps/jetbrains/project-map/README.md">Let Project Map</a></b>　·　<a href="apps/jetbrains/project-map/dist/let-project-map-2.0.0.zip">ZIP ↓</a><br>
Explore up to 6,000 files as a force graph or a spiral. Drag nodes, search by path or focus on a file and its neighbours up to three hops away. Import and wiki links are estimates. Export the graph as PNG.
</td><td width="35%"><a href="docs/assets/let-poster.webp"><img src="docs/assets/let-poster.webp" alt="Code Poster · excerpts from the JetBrains plugin collection in Lavender"></a><br><br>
<b><a href="apps/jetbrains/code-poster/README.md">Let Code Poster</a></b>　·　<a href="apps/jetbrains/code-poster/dist/let-code-poster-1.0.0.zip">ZIP ↓</a><br>
A folder in twelve excerpts or fewer. Choose Lavender, Sage or Paper, review the source text and export a 2400 × 3200 PNG.</td></tr>
</table>

<p align="center"><a href="apps/jetbrains/code-replay/demo/commit-replay.mp4"><img src="apps/jetbrains/code-replay/demo/preview.png" width="78%" alt="Code Replay · sample frame from an animated typing video"></a></p>

**[Let Code Replay](apps/jetbrains/code-replay/README.md)**　·　Reconstruct typing from a selection, a project or Git changes. Watch lines disappear and new code take their place. Export H.264 with local FFmpeg, without recording your screen or keyboard.

[Typing demo](apps/jetbrains/code-replay/demo/code-replay.mp4)　·　[Project demo](apps/jetbrains/code-replay/demo/project-replay.mp4)　·　[Commit demo](apps/jetbrains/code-replay/demo/commit-replay.mp4)

| More tools | Where to find them |
| :--- | :--- |
| **[Let Git Galaxy](apps/jetbrains/git-galaxy/README.md)** · [ZIP ↓](apps/jetbrains/git-galaxy/dist/let-git-galaxy-1.0.0.zip) | Tools → Let Git Galaxy. Search up to 500 local commits, inspect merges and copy a SHA. |
| **[Let Port Manager](apps/jetbrains/port-manager/README.md)** · [ZIP ↓](apps/jetbrains/port-manager/dist/let-port-manager-1.0.0.zip) | Run toolbar, alongside Docker Build. Inspect local ports, PIDs and working directories on Linux with iproute2. |
| **[Let Build Monitor](apps/jetbrains/build-monitor/README.md)** · [ZIP ↓](apps/jetbrains/build-monitor/dist/let-build-monitor-1.0.2.zip) | View → Tool Windows. Track durations, warnings and the longest stage for the last 100 IDE builds and syncs. Terminal commands are not tracked. |

<table>
<tr><td width="50%"><img src="docs/assets/let-snippet.webp" width="100%" alt="A Rust selection rendered by Let Screenshot"></td><td width="50%"><img src="docs/assets/let-card.webp" width="100%" alt="Commit Cards · a local Homelet commit with file and line counts"></td></tr>
<tr><td><b><a href="apps/jetbrains/screenshot/README.md">Let Screenshot</a></b><br>Render selected code in the editor's colors without diagnostics or inlay hints. Copy or save a PNG.</td><td><b><a href="apps/jetbrains/commit-cards/README.md">Let Commit Cards</a></b><br>Turn a local commit into a 1200 × 630 card with its subject, date, hash and change counts.</td></tr>
</table>

<img src="docs/assets/let-workbench.svg" alt="Illustration of the Project tree with file sizes, Markdown export, Docker Build and License Header" width="100%">

| In the project view | In the toolbar |
| :--- | :--- |
| **[Let File Size](apps/jetbrains/file-size/README.md)** · [ZIP ↓](apps/jetbrains/file-size/dist/let-file-size-1.0.0.zip)　Saved file sizes and background folder totals next to names. | **[Docker Build](apps/jetbrains/docker-build/README.md)**　Choose a Dockerfile anywhere in the project, build in its directory and optionally push the image. |
| **[Let Icons](apps/jetbrains/icons/README.md)**　The IDE’s own file and folder icons in grayscale, with their original shapes.<br>**[Let Project Tree](apps/jetbrains/project-tree/README.md)**　Copy a folder hierarchy as text or Markdown. | **[License Header](apps/jetbrains/license-header/README.md)**　Preview a license, fill placeholders and apply headers to one file or a project with undo. |

<a id="mobile"></a>
## 04　·　In your pocket and on your wrist

<img src="docs/assets/let-mobile.svg" alt="LetWidgets illustration · Stretch clock, analog clock, weather, GitHub activity, server status, streak, Code/Life and Photos" width="100%">

**[LetWidgets 4.8 · Android](apps/android/letwidgets/README.md)**　·　[Download standalone APK](apps/android/letwidgets/dist/LetWidgets-4.8-standalone.apk)

Stretch a digital clock to fit a gap, switch analog faces or tap through two cities. Give Photos a shape and rotate a private album. Choose **GitHub + Server**, **Contributions** or **GitHub streak** for your activity. **Code / Life** toggles a Do Not Disturb rule without changing media volume.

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
## 05　·　A quieter browser

<p align="center"><img src="docs/assets/let-index.webp" width="65%" alt="Lavender new tab with a task list and Focus timer">　<img src="docs/assets/let-popup.webp" width="30%" alt="YouTube panel with independent switches for Shorts, comments and recommendations"></p>

**[Let Startpage](apps/firefox/startpage/README.md)** replaces the new tab with a clock, three search engines, shortcuts, tasks and a 25-minute timer shared across tabs. The browser timer is independent of desktop Focus.

**[Let YouTube](apps/firefox/youtube/README.md)** hides Shorts by default. Choose recommendations, chat, comments, end cards and home feed separately or switch to the Focus preset.

[Firefox 140+ · temporary installation and ZIPs](apps/firefox/README.md)　·　Unsigned previews unload on restart. Neither requires a Let theme.

<a id="themes"></a>
## 06　·　Seven shades of monochrome

<img src="docs/assets/let-themes.svg" alt="Monochrome theme illustrations for CLion, RustRover, Zen, Firefox, Telegram, Discord and Spotify" width="100%">

| Collection | What changes |
| :--- | :--- |
| [CLion](themes/clion/README.md) · [RustRover](themes/rustrover/README.md) | Graphite Islands surfaces with editor schemes that retain language and diagnostic colors. |
| [Zen](themes/zen/README.md) · [Firefox](themes/firefox/README.md) | Browser chrome plus separate styles for Google, GitHub, YouTube and ChatGPT. Zen’s ChatGPT theme now matches the sidebar, header and composer backgrounds to the rest of the page. |
| [Telegram](themes/telegram/README.md) · [Discord](themes/discord/README.md) | Desktop and Android chat bubbles for Telegram. A standalone CSS theme for Vencord and Vesktop. |
| [Spotify](themes/spotify/README.md) | A Spicetify palette with a silver play button and rounded cards. Album artwork stays in color. |

<sub>Gallery notes · Desktop panels and browser pages use sample data. Map, poster, snippet and card previews use the plugin renderers. The controls, workbench, Android and theme strips are illustrations. The Settings image predates the Let rename.</sub>

[Repository map](docs/REPOSITORY.md)　·　[Development & tests](docs/DEVELOPMENT.md)　·　[Contributing](CONTRIBUTING.md)　·　[Release notes](changelog.md)

## Inspiration & credits

**[Serpantinum](https://github.com/ilyamiro/serpantinum)** by **Illia Miroshnichenko** inspired the full weather layout and the day-by-hour view in App Activity. Let adapts those ideas to its own GTK and Cairo panels. The two bundled click sounds come directly from Serpantinum: [original sources and hashes](dots/hyprland/config/waybar/SERPANTINUM-SOURCES.txt) · [AGPL-3.0-or-later](dots/hyprland/config/waybar/SERPANTINUM-LICENSE.md).

- **Design:** [Material 3](https://m3.material.io/), Pixel and [end-4's Hyprland dots](https://github.com/end-4/dots-hyprland).
- **Data:** weather from [Open-Meteo](https://open-meteo.com/), IP geolocation by [DB-IP](https://db-ip.com/) and maps made with [Natural Earth](https://www.naturalearthdata.com/). [Network data notices](dots/hyprland/config/waybar/NETWORK-SOURCES.txt).
- **Licensing:** the [desktop license](dots/hyprland/LICENSE) is MIT. Bundled assets, fonts and other components have their own terms. There is no single license for the whole collection.

<p align="center"><sub>✦　<a href="#the-desktop">Back to the gallery</a>　·　<a href="changelog.md">Release notes</a>　✦</sub></p>
