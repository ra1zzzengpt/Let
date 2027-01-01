<a id="top"></a>
![Let · Make yourself at home · Arch Linux and Hyprland](docs/assets/let-hero.svg)

# Let

A Material 3 desktop for **Arch Linux and Hyprland**. Group windows into spaces, build a different widget layout for each monitor and control the shell from one Settings window. The desktop runs on Lua, GTK, Cairo and Wayland layer shell.

**[Install](#install)** · [Spaces](#spaces) · [Settings](#settings) · [3D models](#hardware) · [Widgets](#widgets) · [Dock & tools](#tools) · [Waybar](#waybar) · [Server](#server) · [Displays & lock](#displays) · [Capture](#studio)

[![A sample Lavender desktop with Waybar, weather, Bubble clock, analog dial, player, network graph and Dock](docs/assets/let-desktop.webp)](docs/assets/let-desktop.webp)

*Lavender · A sample layout assembled from the desktop renderers. The galleries use demo data, not a live session. Open an image for a closer look.*

**Just here for the apps?** [JetBrains plugins](#jetbrains) · [Android apps & Wear OS](#mobile) · [Firefox extensions](#firefox) · [Monochrome themes](#themes) · [Server agent](apps/server/agent/README.md). Each works independently of the desktop.

<a id="start-here"></a>
<a id="install"></a>
## Install the desktop

Use an Arch-based system with a **Lua-capable Hyprland**. Run the wizard as your normal user. Start with a dry run to see the plan before changing anything.

```sh
git clone https://github.com/ra1zzzengpt/Homelet.git
cd Homelet
bash install.sh --dry-run
bash install.sh
```

Use `bash install.sh --advanced` to choose components, services and themes. The installer backs up the files it replaces. See the [installer and restore guide](installers/let/README.md) for `--restore`, or follow the [manual setup](docs/INSTALL.md).

**First login:** press **Super + I** to open Let Settings. Pick a palette in **Appearance**, configure your city under **Services → Weather**, then open **Desktop widgets** to place a clock or forecast. **Super + Tab** opens the space overview.

<details>
<summary><b>Updating an existing installation</b></summary>

Use **Settings → About → Check for updates** for a stable release. From an updated checkout, preview the config changes first. Save or cancel any open widget edits before applying them.

```sh
python3 dots/hyprland/apply-material.py --check
python3 dots/hyprland/apply-material.py
```

The updater backs up changed files and reports local conflicts. Keep personal monitor overrides in `host.lua`. The optional SDDM theme has a separate installation step.

[Update and restore](dots/hyprland/README.md#material-redesign-apply-review-and-restore) · [Desktop backups](dots/hyprland/README.md#desktop-backups) · [v3.1.0 upgrade notes](changelog.md#upgrading-to-v310)

</details>

<a id="the-desktop"></a>
<a id="desktop"></a>
<a id="spaces"></a>
## Spaces and workspaces

Keep work in one space and personal apps in another. **Each of the ten spaces has ten numbered workspaces.** If your editor is on desktop 3 in space 1, **Super + Ctrl + 2** takes you to desktop 3 in space 2. **Super + Ctrl + 1** brings you back.

| **Super + Tab** · all ten spaces | **Right-click a space** · inspect its desktops |
| :--- | :--- |
| ![Space cards with miniature layouts of their ten desktops](docs/assets/let-spaces.webp) | ![Named workspaces with app icons and window positions](docs/assets/let-workspaces.webp) |
| Click a space to enter it. **Workspaces** opens the current space. | Select a desktop, rename it or send a window there. **Backspace** returns to all spaces. |

| Default shortcut | Action |
| :--- | :--- |
| **Super + 1…9, 0** | Switch desktops in this space. Zero selects the tenth slot. |
| **Super + Ctrl + 1…9, 0** | Change spaces and keep the local desktop number. |
| **Add Shift** to either number shortcut | Move the focused window to that destination. |
| **Super + Ctrl + wheel** | Step through spaces. A three-finger horizontal swipe stays inside the current space. |

Waybar follows the focused space. The Dock filters windows by the space on its monitor. The overview draws app icons and window geometry, not screenshots or window titles. **Spaces share one login:** files, clipboard, notifications, pinned windows and background processes are shared.

**Dev session** · Click `</>` beside the workspace buttons to arrange CLion, RustRover, Zen with Telegram, and Kitty with WezTerm across four desktops in the current space. Edit the assignments under **Services → Dev session**.

[Space rules](dots/hyprland/README.md#spaces-and-workspaces) · [Overview controls](dots/hyprland/README.md#workspace-overview) · [Dev session](dots/hyprland/README.md#one-click-development-session) · [All keybinds](dots/hyprland/README.md#keys)

<a id="settings"></a>
## Let Settings

Click the Let symbol in Waybar or press **Super + I**. Search in English or Russian, or browse the five groups in the sidebar.

[![Let Settings · Appearance, palette picker and wallpaper controls](docs/assets/let-settings-v3.webp)](docs/assets/let-settings-v3.webp)

| Group | What you can change |
| :--- | :--- |
| **Desktop** | Appearance, desktop widgets, lock screen, Waybar layout, Dock and Quick Actions. |
| **System** | Displays, sounds and motion, app activity, Pacman/AUR updates and local backups. |
| **Input** | Keyboard layouts, touchpad gestures, mouse profiles, button mappings and shortcuts. |
| **Services** | Weather location, GitHub username, SSH and telemetry, development session apps. |
| **About** | Hardware, 3D component views, configuration files, version, changelog and release updates. |

![Settings service previews · Server rack, Weather and GitHub contribution matrix](docs/assets/let-services-preview.webp)

**Super + W** opens the local wallpaper gallery. Add folders, search by filename, star favorites and keep the original colors or apply grayscale or a palette tint. [Shuffle wallpapers](dots/hyprland/README.md#local-wallpapers) at startup or on a timer with random transitions. Muted video loops use a still image on the lock screen. **Super + Shift + W** switches between twelve palettes.

<a id="hardware"></a>
## About System · 3D hardware

Open **Settings → About → About System**. Drag to orbit, scroll to zoom, select a component badge to inspect a detail, or press **Home** to reset the view. The hardware facts come from the current machine. The models are illustrations, not scans of every possible part.

### Desktop PC

![Desktop GPU, CPU, RAM, NVMe drive, motherboard and processor contacts](docs/assets/let-models.webp)

The desktop set uses separate raymarching shaders. Inspect the dual-fan shroud, CPU contacts, DIMM slots, PCIe connectors and drive heatsink.

[MSI RTX 5060 Ventus 2X](dots/hyprland/config/waybar/gpu.frag) · [Intel Core i5-12400F](dots/hyprland/config/waybar/cpu.frag) · [Gigabyte H610M K](dots/hyprland/config/waybar/mobo.frag) · [Kingston FURY Beast DDR4](dots/hyprland/config/waybar/ram.frag) · [XPG GAMMIX S11 Pro](dots/hyprland/config/waybar/storage.frag)

### Laptop · Huawei FLMH-XX

![Laptop models from left to right: integrated Intel Arc tile, Core Ultra package, logic board, soldered LPDDR and bare M.2 SSD](docs/assets/let-laptop.webp)

**Left to right:** integrated Intel Arc graphics, Core Ultra 7 155H package, compact logic board, soldered LPDDR with its underside exposed, and bare NVMe storage. All five views share **one GLSL 3.30 program** to reduce first-open shader compilation.

[Local detection](dots/hyprland/config/hypr/material/system_overview.py) selects the [laptop illustrations](dots/hyprland/config/hypr/material/laptop_models.py) by component. A discrete GPU or a replacement drive can keep a desktop illustration even when other parts use the laptop set.

<details>
<summary>Desktop component detail views</summary>

![Graphics card, motherboard, processor, memory and SSD in their inspection views](docs/assets/let-3d-hardware.webp)

</details>

### Peripherals and shortcuts

![Logitech G435 headset, FIFINE AM8 microphone, Attack Shark R5 Ultra mouse and Keychron Q11 split keyboard](docs/assets/let-3d-peripherals.webp)

- **Logitech G435 LIGHTSPEED** · Rotate the headset inside its battery ring and adjust the current output or individual apps. The [optional receiver helper](dots/hyprland/README.md#wireless-batteries) provides charge estimates.
- **FIFINE AM8** · Inspect the microphone in its input panel. The separate Waybar activity light shows when an application is capturing audio.
- **Attack Shark R5 Ultra** · Explore the mouse and configure pointer behavior and button shortcuts.
- **Keychron Q11** · The split keyboard visualizer shows shortcut assignments in Settings.

<a id="widgets"></a>
## Desktop widgets · 22 information tiles and 23 shapes

![Bubble clock in Indigo, Plum, Sage and Copper](docs/assets/let-bubble-clock.webp)

Desktop widgets sit behind windows and let clicks pass through. In the overlay editor, move, scale or rotate them on each monitor. **Save** records the layout; **Esc** discards the edit. The lock screen has its own layout.

[![All 22 information widgets in six rows with sample readings](docs/assets/let-widget-gallery.webp)](docs/assets/let-widget-gallery.webp)

| Gallery row | Widgets, left to right |
| :--- | :--- |
| **1 · Today** | Analog clock, Pixel Inflate Bubble clock, calendar, weather and hourly forecast. |
| **2 · Playback and time** | Music player, CAVA equalizer, compact uptime, system uptime dial. |
| **3 · Hardware** | CPU, GPU, memory, storage, battery. |
| **4 · Sensors and traffic** | GPU temperature, local network traffic, network graph, remote server traffic. |
| **5 · Services** | Server overview, paginated Docker containers, GitHub streak. |
| **6 · Activity** | GitHub contributions and commits, foreground app usage. |

![All 23 decorative widget silhouettes in the desktop picker](docs/assets/let-shapes.webp)

Choose a still silhouette or animate a live shape. The gallery uses colored backdrops to separate the examples; the desktop draws directly over the wallpaper. Metrics, feeds and the equalizer run on demand.

[Widget guide](dots/hyprland/README.md#desktop-widgets) · [Shapes and color modes](dots/hyprland/README.md#live-shapes-and-wallpaper-colors) · [Catalog and layout format](dots/hyprland/config/hypr/material/widget_layout.py) · [More examples](docs/assets/let-widgets.png)

<a id="tools"></a>
## Dock, search and Quick Actions

Pin favorite apps beside running windows. Configure the Dock’s position, icon size, hover magnification, auto-hide and workspace filter from **Settings → Desktop → Dock**.

| **Super + D** · application search | **Super + C** · clipboard history |
| :--- | :--- |
| ![Application launcher with Let Settings selected](docs/assets/let-launcher.webp) | ![Clipboard search, pinned text and image thumbnail using sample entries](docs/assets/let-clipboard.webp) |
| Search by name or executable, move with the arrows and launch with Enter. | Filter text, images or pins. Select an entry to copy it back. History stays on this machine. |

**Super + N** or an edge hover opens Quick Actions. Write notes, sketch freehand, keep a checklist or evaluate an expression. Pin the drawer while you work and return to it later.

| Tasks | Calculator |
| :---: | :---: |
| ![Quick Actions checklist](docs/assets/let-tasks.webp) | ![Quick Actions calculator showing a pixel count](docs/assets/let-calc.webp) |

**Super + T** opens Kitty, **Super + E** opens Files and **Super + F** starts Zen. Switch layouts with **Super + Space**. Remap keys under **Input → Shortcuts**. The dots also include [Fuzzel](dots/hyprland/config/fuzzel/), [Fastfetch](dots/hyprland/config/fastfetch/) and [Kitty](dots/hyprland/config/kitty/) configuration.

<a id="waybar"></a>
## Waybar and its popups

Place Waybar on any of the four edges. Drag modules between groups in Settings, hide unused ones and choose numbers, app icons or both for workspaces. The active desktop gets a petal in number mode and an outlined capsule in icon modes. Popups follow the panel edge.

| Weather | Music and sound |
| :--- | :--- |
| ![Seven-day orbital weather forecast](docs/assets/let-weather.webp) | ![Turntable player and audio mixer](docs/assets/let-music.webp) |
| Choose a day, follow sunrise and sunset around the dial and page through the hourly forecast. | Scrub the waveform, follow synchronized lyrics, inspect the spectrum, switch devices and mix individual PipeWire streams. |

| Clock and Focus | Notification Center |
| :--- | :--- |
| ![Clock hub with day progress, calendar and world clocks](docs/assets/let-time.webp) | ![Grouped notifications with search and Do Not Disturb](docs/assets/let-notifications.webp) |
| Click the time for world clocks, calendar, timer, stopwatch or a quiet Focus session followed by a break. | The bell opens searchable Mako notifications. Filter active cards, swipe to dismiss or enable Do Not Disturb. |

| Wi-Fi | Bluetooth |
| :--- | :--- |
| ![NetworkManager wireless status with sample access points](docs/assets/let-wifi.webp) | ![Bluetooth connections and peripheral batteries](docs/assets/let-bluetooth.webp) |
| Check signal, rates and connection details, rescan or join a network. | Pair devices, inspect charge levels and select supported audio profiles. |

| Mullvad VPN | Laptop power |
| :--- | :--- |
| ![Mullvad panel with a sample location](docs/assets/let-vpn.webp) | ![Battery runtime, health, power draw and performance profiles](docs/assets/let-battery.webp) |
| Check the tunnel, choose a country and connect or disconnect through the installed Mullvad client. | Inspect remaining time, current draw and health. Switch between the profiles available on the machine. |

| App activity | Key Stats |
| :--- | :--- |
| ![App usage by hour and application](docs/assets/let-activity.png) | ![Key press counts and streaks](docs/assets/let-keys.png) |
| Review foreground time by app class, not window titles or URLs. Pause tracking or clear the local history. | View hourly and daily counts without storing which keys were pressed or what you typed. |

| Ethernet traffic | GitHub |
| :--- | :--- |
| ![Offline world map of network activity by country](docs/assets/let-network.png) | ![Sample GitHub contribution grid and recent commits](docs/assets/let-git.webp) |
| An offline map uses bundled DB-IP and Natural Earth data to group recent TCP activity by country. | Inspect public contributions, streaks, commits, repositories, open pull requests and issues. |

The **power** button opens the system drawer with quick controls, notifications and confirmed power actions. Separate CPU and memory popups show local statistics. The tray, keyboard language, microphone, volume, brightness and recording indicators sit alongside them.

[Controls at a glance](docs/assets/let-controls.svg) · [Panel controls](dots/hyprland/README.md#panel-popups) · [Weather setup](dots/hyprland/README.md#weather) · [Motion and sound](dots/hyprland/README.md#waybar-hover-and-click-feedback) · [Activity dashboards](dots/hyprland/README.md#app-activity-and-github-dashboards)

<a id="server"></a>
## Server and Docker

Set the host, SSH user and port under **Services → Server**. Without an agent the panel checks SSH reachability. Add the optional [read-only Python agent](apps/server/agent/README.md) for host and Docker metrics. Its HTTP API accepts authenticated GET requests; the **Open SSH** button launches WezTerm separately.

| Waybar · host overview | Waybar · Docker search |
| :--- | :--- |
| ![Server CPU, RAM, disks, network and uptime](docs/assets/let-server.webp) | ![Docker tab filtered by service](docs/assets/let-docker.webp) |
| Check per-core load, storage and traffic. Failing containers surface first. | Search by name, image, Compose service, health or port across refreshes. |
| **Desktop · server rack** | **Desktop · container list** |
| ![Compact server rack tile](docs/assets/let-tile.webp) | ![Container tile with service status](docs/assets/let-tile-list.webp) |

[Example configuration](dots/hyprland/config/waybar/ssh.example.json) · [SSH and agent setup](dots/hyprland/README.md#server-status-ssh-and-agent)

<a id="displays"></a>
## Displays, login and lock screen

![Displays Studio with two monitors and a highlighted cursor crossing](docs/assets/let-displays.webp)

**Settings → System → Displays** uses logical monitor sizes. Drag screens together to snap their edges. Green bridges show where the pointer can cross. Adjust resolution, refresh rate, scale, rotation, flip, coordinates, VRR and color depth. A live layout reverts after **15 seconds** unless confirmed.

![Split Gates curtains, rotating lock and Bubble clock with password shapes](docs/assets/let-lock-modes.webp)

**Super + L** locks the session. Arrange the clock, date, user, keyboard layout, unlock hint and password field independently of the desktop. Hypridle handles the idle timeout and pre-sleep lock. The optional [SDDM theme](dots/hyprland/config/sddm/minimal-hyprland/) styles the login screen separately.

<details>
<summary><b>Lock transitions and password feedback</b></summary>

Choose **Crossfade**, **Split Gates** curtains or the rotating **Caelestia Lock** transition. Optional geometric password feedback uses input length and timing, not the characters. Build the patched Hyprlock renderer for native effects; system Hyprlock remains the fallback.

```sh
bash dots/hyprland/tools/build-material-lock.sh
```

[Lock editor](dots/hyprland/README.md#lock-screen-editor) · [Multiple monitors](dots/hyprland/README.md#multiple-monitors) · [Laptop behavior](dots/hyprland/README.md#laptop-behavior)

</details>

<a id="studio"></a>
## Screenshot Studio and Let Clips

| Screenshot Studio | Let Clips |
| :--- | :--- |
| ![Screenshot editor with annotations and frame tools](docs/assets/let-studio.png) | ![Let Clips timeline with a sample desktop frame and trim markers](docs/assets/let-clips.webp) |
| Annotate with a pen, marker, arrows, shapes and text. Crop or frame the result. Use **Cover** rather than blur to hide private details. **Ctrl + C** copies; **Ctrl + S** saves a PNG. | Click **REC** or repeat the shortcut to stop. Scrub, press **I** and **O** to set trim points, crop, mute and export MP4 or GIF. The original recording stays in `Videos/Recordings`. |

| Shortcut | Capture |
| :--- | :--- |
| **Super + Shift + S** | Select a region and open Screenshot Studio. |
| **Print** / **Super + Print** | Copy a region / all displays. Add **Shift** to edit in Satty. |
| **Super + Shift + R** or **Super + Ctrl + Print** | Record the focused display. |
| **Ctrl + Print** | Record a region on one display. |
| **Ctrl + Shift + Print** | Open a video or start recording with optional system sound, not microphone audio. |

[Recording and export guide](dots/hyprland/README.md#let-clips--screen-recording-and-video-editor) · [Desktop guide](dots/hyprland/README.md) · [Back to top](#top)

---

<a id="jetbrains"></a>
## JetBrains · 17 standalone plugins

In the IDE, choose **Settings → Plugins → ⚙ → Install Plugin from Disk…** and select a ZIP without unpacking it. The fifteen Let plugins target IntelliJ Platform **2026.2+**; Docker Build and License Header support **2025.3+**. [Full plugin guide &amp; offline builds](apps/jetbrains/README.md).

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
| [Let Database Map](apps/jetbrains/database-map/README.md) | Monochrome ER diagrams from Database Tools in CLion and RustRover. Trace foreign keys, move tables and export PNGs. [Preview](docs/assets/let-database-map.png) | [ZIP · 1.0.1](apps/jetbrains/database-map/dist/let-database-map-1.0.1.zip) |
| [Let Minimap](apps/jetbrains/minimap/README.md) | VS Code-style code minimap with miniature glyphs, Ctrl+Wheel zoom, and corner/edge drag-to-resize for long lines. | [ZIP · 2.0.0](apps/jetbrains/minimap/dist/let-minimap-2.0.0.zip) |
| [Let Code Poster](apps/jetbrains/code-poster/README.md) | Compose multi-file source code posters. | [ZIP · 1.0.0](apps/jetbrains/code-poster/dist/let-code-poster-1.0.0.zip) |
| [Let Screenshot](apps/jetbrains/screenshot/README.md) | Copy or export clean syntax-highlighted code snippets. | [ZIP · 1.0.0](apps/jetbrains/screenshot/dist/let-screenshot-1.0.0.zip) |
| [Let Code Replay](apps/jetbrains/code-replay/README.md) | Export typing sessions and Git diffs as H.264 MP4s. | [ZIP · 2.3.0](apps/jetbrains/code-replay/dist/let-code-replay-2.3.0.zip) |
| [Let Commit Cards](apps/jetbrains/commit-cards/README.md) | Render 1200 × 630 visual commit cards. | [ZIP · 1.0.0](apps/jetbrains/commit-cards/dist/let-commit-cards-1.0.0.zip) |
| [Let Git Galaxy](apps/jetbrains/git-galaxy/README.md) | Search up to 500 local commits, inspect merges and copy hashes. | [ZIP · 1.0.0](apps/jetbrains/git-galaxy/dist/let-git-galaxy-1.0.0.zip) |
| [Let Project Tree](apps/jetbrains/project-tree/README.md) | Copy directory hierarchies as plain text or Markdown. | [ZIP · 1.0.0](apps/jetbrains/project-tree/dist/let-project-tree-1.0.0.zip) |
| [Let File Size](apps/jetbrains/file-size/README.md) | Inline file sizes and folder totals in the Project tool window. | [ZIP · 1.0.0](apps/jetbrains/file-size/dist/let-file-size-1.0.0.zip) |
| [Let File Modified](apps/jetbrains/file-modified/README.md) | Right-click a file or editor tab to see its modification time. Click to copy. | [ZIP · 1.0.0](apps/jetbrains/file-modified/dist/let-file-modified-1.0.0.zip) |
| [Code Pet](apps/jetbrains/code-pet/README.md) | Adopt up to five pets per project: Tux, Codex, Clawd and DeepSeek. They react to builds, runs, debugging and commits. | [ZIP · 2.8.0](apps/jetbrains/code-pet/dist/let-code-pet-2.8.0.zip) |
| [Let Icons](apps/jetbrains/icons/README.md) | Preserve IDE icon geometry in calm monochrome grayscale. | [ZIP · 2.0.0](apps/jetbrains/icons/dist/let-icons-2.0.0.zip) |
| [Let Port Manager](apps/jetbrains/port-manager/README.md) | Inspect active Linux listening ports, PIDs and working directories via `iproute2`. | [ZIP · 1.0.0](apps/jetbrains/port-manager/dist/let-port-manager-1.0.0.zip) |
| [Let Build Monitor](apps/jetbrains/build-monitor/README.md) | Track and compare the last 100 builds, Gradle/Cargo syncs, warnings and slow stages. | [ZIP · 1.0.2](apps/jetbrains/build-monitor/dist/let-build-monitor-1.0.2.zip) |
| [Docker Build](apps/jetbrains/docker-build/README.md) | Pick a Dockerfile, build its image and optionally push from the IDE. | [ZIP · 1.3.0](apps/jetbrains/docker-build/dist/docker-build-1.3.0.zip) |
| [License Header](apps/jetbrains/license-header/README.md) | Preview and apply license headers with full undo support. | [ZIP · 1.0.0](apps/jetbrains/license-header/dist/license-header-1.0.0.zip) |

---

<a id="mobile"></a>
## Android &amp; Wear OS

**[Let Pixel Updater · Desktop USB companion](apps/pixel-updater/README.md)** · `python3 apps/pixel-updater/pixel_updater.py`

[![Let Pixel Updater showing the interactive 3D Google Pixel 10 Pro on the left and wired LetWidgets / Let Island update controls on the right](docs/assets/let-pixel-updater.webp)](docs/assets/let-pixel-updater.webp)

Both updaters open as centered popups like App Activity on Hyprland. Press **Esc** or launch again to close when idle.

Update **LetWidgets**, **Let Island** and custom `.apk` packages on a wired **Google Pixel 10 Pro** over USB (`adb`). The charge dial and device card show battery level, Android version, API level, security patch and codename. Rotate the cached OpenGL 3.3 3D Pixel 10 Pro on the left (4 camera poses, 5 finishes, live OLED status), and compare installed versions, rebuild &amp; install in one click, or jump straight to Pixel permission screens on the right.

**[Let Pixel Watch Updater · Desktop Wear OS companion](apps/pixel-watch-updater/README.md)** · `python3 apps/pixel-watch-updater/pixel_watch_updater.py`

[![Let Pixel Watch Updater with the charge dial and system details](docs/assets/let-pixel-watch-updater.webp)](docs/assets/let-pixel-watch-updater.webp)

Update **Let Bubble Arcs** and custom Wear OS `.apk` packages on **Google Pixel Watch 4** over Wireless Debugging (`adb pair` / `adb connect` / mDNS) with an interactive cached 3D Pixel Watch 4 studio view.

**[Let Island 1.6 · Android 8+](apps/android/letisland/README.md)** · [Download signed APK](apps/android/letisland/dist/Let-Island-1.6.apk)

A floating pill for music controls, focus timers and charging. Tap to expand, swipe up to collapse or hold to open settings. Try the interactive preview without granting any permissions.

<img src="docs/assets/let-mobile.svg" alt="LetWidgets Android showcase: clocks, weather, GitHub, server, streak, Code/Life and Photos" width="100%">

**[LetWidgets 5.0 · Android](apps/android/letwidgets/README.md)** · [Download standalone APK](apps/android/letwidgets/dist/LetWidgets-5.0-standalone.apk) · [Light and dark widgets](apps/android/letwidgets/pixel-widgets.webp)

**New signing certificate:** export photos and note settings before uninstalling 4.x. The separate 4.9 Preview can stay installed.

14 widgets without third-party dependencies. Choose four Material You faces, digital or world clocks, a stopwatch, battery, weather capsule, hourly/weekly forecast and At a glance. Stretch a clock, rotate a private photo frame, monitor GitHub + Server, contributions or streak, and switch Code / Life without changing media volume.

<a id="on-your-phone-and-watch"></a>
<a id="на-часы-wear-installer-2"></a>
<table>
<tr>
<td width="24%" align="center"><img width="180" src="apps/wear-os/watchfaces/bubble/src/main/res/drawable/preview.png" alt="Let Bubble Arcs Wear OS watch face"></td>
<td>
  <b>Let Bubble Arcs · Wear OS 4+</b> (1.6 source, 1.5 signed build)<br><br>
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
## Firefox extensions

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
## Seven monochrome themes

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
## Build and maintain Let

| Directory | Contents &amp; Entry Points |
| :--- | :--- |
| [dots/hyprland](dots/hyprland/) | [Desktop configs](dots/hyprland/config/) · [Native lock &amp; Waybar C/C++ tools](dots/hyprland/tools/) · [Update manifest](dots/hyprland/material-update.json) · [Tests](dots/hyprland/tests/) |
| [apps](apps/) | [JetBrains builder](apps/jetbrains/build.py) · [Firefox builder](apps/firefox/build.py) · [Android](apps/android/letwidgets/) · [Pixel Updater](apps/pixel-updater/README.md) · [Pixel Watch Updater](apps/pixel-watch-updater/README.md) · [Wear OS](apps/wear-os/watchfaces/) · [Server agent &amp; tests](apps/server/agent/tests/) |
| [themes](themes/) | [Rebuild all seven themes](scripts/build-themes.py) |
| [installers/let](installers/let/) | [Shell wizard](install.sh) · [Python CLI](let.py) · [Example JSON plan](installers/let/example-plan.json) · [Rollback guide](installers/let/README.md) |
| [scripts](scripts/) &amp; [workflows](.github/workflows/) | [Repo integrity checker](scripts/check.py) · [Release guide](docs/RELEASING.md) |
| [docs](docs/) | [Repository overview](docs/REPOSITORY.md) · [Project guide](AGENTS.md) · [Development &amp; testing](docs/DEVELOPMENT.md) · [Contributing](CONTRIBUTING.md) · [Changelog](changelog.md) · [v3.1.0 notes](changelog.md#v310) |

[Original Let artwork](logo.jpg) · [Transparent PNG](docs/assets/logo.png) · [Vector mark](dots/hyprland/config/waybar/settings-logo.svg)

## Inspiration and credits

- **[Serpantinum](https://github.com/ilyamiro/serpantinum)** by **Illia Miroshnichenko** inspired the turntable media player, orbital weather, Application Dock, Quick Actions drawer and App Activity hourly view. The two bundled click sounds come from Serpantinum: [sources &amp; hashes](dots/hyprland/config/waybar/SERPANTINUM-SOURCES.txt) · [AGPL-3.0-or-later](dots/hyprland/config/waybar/SERPANTINUM-LICENSE.md).
- **[Caelestia Shell](https://github.com/caelestia-dots/shell)** inspired the rotating squircle-to-fullscreen lock transition and `✦` password character shapes.
- **Design &amp; Data:** [Material 3](https://m3.material.io/), Google Pixel, [end-4’s Hyprland dots](https://github.com/end-4/dots-hyprland), [Open-Meteo](https://open-meteo.com/), [DB-IP](https://db-ip.com/) and [Natural Earth](https://www.naturalearthdata.com/) ([network data notices](dots/hyprland/config/waybar/NETWORK-SOURCES.txt)).
- **Licensing:** the [Hyprland desktop](dots/hyprland/LICENSE) is MIT-licensed; bundled fonts, shaders, sounds and standalone apps carry their own licenses.

<p align="center"><sub>✦　<a href="#top">Back to top</a>　·　<a href="changelog.md">Release notes</a>　·　<a href="dots/hyprland/README.md">Desktop guide</a>　✦</sub></p>
