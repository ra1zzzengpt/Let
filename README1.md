<div align="center">

<a href="dots/hyprland/README.md">
  <img src="docs/assets/let-hero.svg" alt="Let 3.1.0 · Make yourself at home. Arch Linux and Hyprland." width="100%">
</a>

<br>

<h1>Let · Make Yourself at Home</h1>

<p>
  <strong>A cohesive personal computing ecosystem</strong> spanning an Arch Linux &amp; Hyprland desktop,<br>
  13 JetBrains IDE plugins, 8 Android widgets, a Wear OS watch face, 2 Firefox extensions,<br>
  a zero-dependency server monitoring agent, and 7 monochrome themes.
</p>

<p>
  <a href="changelog.md#v310"><img src="https://img.shields.io/badge/Let-v3.1.0-1f1f1f?style=for-the-badge&labelColor=2d2d2d&color=b5d4ad" alt="Let v3.1.0"></a>
  <a href="dots/hyprland/README.md"><img src="https://img.shields.io/badge/Hyprland-Lua%20%2B%20GTK3-1f1f1f?style=for-the-badge&labelColor=2d2d2d&color=d0bcff" alt="Hyprland"></a>
  <a href="apps/jetbrains/README.md"><img src="https://img.shields.io/badge/JetBrains-13%20Plugins-1f1f1f?style=for-the-badge&labelColor=2d2d2d&color=a2c9eb" alt="13 JetBrains Plugins"></a>
  <a href="apps/android/letwidgets/README.md"><img src="https://img.shields.io/badge/Android-LetWidgets%204.8-1f1f1f?style=for-the-badge&labelColor=2d2d2d&color=80cba1" alt="Android LetWidgets 4.8"></a>
  <a href="apps/wear-os/watchfaces/README.md"><img src="https://img.shields.io/badge/Wear%20OS-Bubble%20Arcs%201.5-1f1f1f?style=for-the-badge&labelColor=2d2d2d&color=dfc48d" alt="Wear OS Bubble Arcs 1.5"></a>
  <a href="#themes"><img src="https://img.shields.io/badge/Themes-7%20Collections-1f1f1f?style=for-the-badge&labelColor=2d2d2d&color=c5c5c5" alt="7 Themes"></a>
</p>

<p>
  <a href="#ecosystem"><strong>Ecosystem</strong></a> &nbsp;✦&nbsp;
  <a href="#quick-start"><strong>Quick Start</strong></a> &nbsp;✦&nbsp;
  <a href="#desktop"><strong>Desktop</strong></a> &nbsp;✦&nbsp;
  <a href="#3d-models"><strong>3D Models</strong></a> &nbsp;✦&nbsp;
  <a href="#capture"><strong>Capture</strong></a> &nbsp;✦&nbsp;
  <a href="#jetbrains"><strong>JetBrains</strong></a> &nbsp;✦&nbsp;
  <a href="#mobile"><strong>Mobile &amp; Watch</strong></a> &nbsp;✦&nbsp;
  <a href="#browser"><strong>Firefox</strong></a> &nbsp;✦&nbsp;
  <a href="#server-agent"><strong>Server Agent</strong></a> &nbsp;✦&nbsp;
  <a href="#themes"><strong>Themes</strong></a> &nbsp;✦&nbsp;
  <a href="#repository-map"><strong>Repo Map</strong></a>
</p>

<br>

<a href="dots/hyprland/README.md">
  <img src="docs/assets/let-widgets.png" width="100%" alt="Let Desktop widgets in Lavender, Ocean, Copper and Lagoon palettes">
</a>

<sub>
  <strong>12 adaptive palettes</strong> · Transparent Cairo desktop &amp; lock-screen widgets · Interactive 3D peripheral &amp; hardware panels · Local-first privacy
</sub>

</div>

<br>

> [!TIP]
> **New in [Let v3.1.0](changelog.md#v310) &amp; latest `master`:** Force-directed [Project Map 2.0](apps/jetbrains/project-map/README.md), [Git Galaxy](apps/jetbrains/git-galaxy/README.md), [Port Manager](apps/jetbrains/port-manager/README.md), [Build Monitor](apps/jetbrains/build-monitor/README.md), swipe-to-dismiss notifications, collapsible accordion sidebar in **Let Settings**, plus interactive 3D hardware previews (**About System**, **Keychron Q11**, **Attack Shark R5 Ultra**, **Logitech G435**, **FIFINE mic**).

---

<a id="ecosystem"></a>
## ✦ Ecosystem at a Glance

Everything in **Homelet** lives in one structured monorepo. Install the complete Hyprland desktop or pick any standalone plugin, APK, browser extension, theme, or Docker agent independently.

<table>
  <thead>
    <tr>
      <th align="left" width="22%">Layer</th>
      <th align="left" width="26%">Directory</th>
      <th align="left">What's Inside</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>Desktop Shell</strong></td>
      <td><a href="dots/hyprland/README.md"><code>dots/hyprland/</code></a></td>
      <td>Hyprland (Lua), Waybar, Kitty, Fuzzel, Mako, SDDM, <strong>Let Settings</strong>, Desktop &amp; Lock-screen widgets, <strong>Screenshot Studio</strong>, <strong>Let Clips</strong>, 12 palettes</td>
    </tr>
    <tr>
      <td><strong>Installer &amp; CLI</strong></td>
      <td><a href="installers/let/README.md"><code>installers/let/</code></a> · <a href="install.sh"><code>install.sh</code></a></td>
      <td>Interactive wizard (<code>bash install.sh</code> / <code>python3 let.py</code>), declarative JSON plans, dry-run preview, automatic backups &amp; instant <code>--restore</code></td>
    </tr>
    <tr>
      <td><strong>JetBrains Suite</strong></td>
      <td><a href="apps/jetbrains/README.md"><code>apps/jetbrains/</code></a></td>
      <td><strong>13 independent IDE plugins</strong> with prebuilt ZIPs &amp; SHA256SUMS — graphs, video replays, Git maps, build timing, ports, posters, screenshots &amp; more</td>
    </tr>
    <tr>
      <td><strong>Android</strong></td>
      <td><a href="apps/android/letwidgets/README.md"><code>apps/android/letwidgets/</code></a></td>
      <td><strong>LetWidgets 4.8</strong> — 8 monochrome home-screen widgets, 10 Material shapes, invisible edge zones, offline ZIP photo backup, Code/Life DND toggle</td>
    </tr>
    <tr>
      <td><strong>Wear OS</strong></td>
      <td><a href="apps/wear-os/watchfaces/README.md"><code>apps/wear-os/watchfaces/</code></a></td>
      <td><strong>Let Bubble Arcs 1.5</strong> — tilted bubble typography with 4 curved arc complications, 2 side slots &amp; low-power outlined always-on mode</td>
    </tr>
    <tr>
      <td><strong>Firefox Add-ons</strong></td>
      <td><a href="apps/firefox/README.md"><code>apps/firefox/</code></a></td>
      <td><strong>Let Startpage</strong> (clean new tab + tasks + Focus timer) &amp; <strong>Let YouTube</strong> (granular distraction &amp; Shorts blocker)</td>
    </tr>
    <tr>
      <td><strong>Server Agent</strong></td>
      <td><a href="apps/server/agent/README.md"><code>apps/server/agent/</code></a></td>
      <td>Zero-dependency Python + Docker read-only host &amp; container telemetry daemon with Bearer auth &amp; one-command Waybar pairing</td>
    </tr>
    <tr>
      <td><strong>Monochrome Themes</strong></td>
      <td><a href="#themes"><code>themes/</code></a></td>
      <td><strong>7 cohesive dark monochrome collections</strong> for CLion, RustRover, Zen, Firefox, Telegram (Desktop &amp; Android), Discord (Vencord/Vesktop) &amp; Spotify (Spicetify)</td>
    </tr>
  </tbody>
</table>

---

<a id="quick-start"></a>
## 00 · Quick Start & Safe Updates

**Requirements for the desktop:** Arch Linux (or derivative) + Hyprland with Lua support. Run as your normal user — never as root.

```sh
git clone https://github.com/ra1zzzengpt/Homelet.git
cd Homelet
bash install.sh --dry-run   # preview every planned action without touching files
bash install.sh             # install with automatic backups
```

<table>
  <tr>
    <td width="33%" valign="top">
      <strong>Customize install</strong><br>
      Run <code>bash install.sh --advanced</code> to choose profiles, services, and themes, or use a declarative plan via <code>python3 let.py --plan</code>.
    </td>
    <td width="33%" valign="top">
      <strong>Safe rollback</strong><br>
      Every install saves a snapshot. Revert cleanly anytime with <code>python3 let.py --restore</code>.
    </td>
    <td width="33%" valign="top">
      <strong>First launch</strong><br>
      After login, press <kbd>Super</kbd> + <kbd>I</kbd> to open <strong>Let Settings</strong>, pick a palette, arrange widgets, and bind shortcuts.
    </td>
  </tr>
</table>

<details>
<summary><strong>Already running Let?</strong> Update non-destructively without losing personal settings</summary>

<br>

Open **Let Settings → About → Check for updates** to pull the latest stable GitHub release, or apply directly from a pulled checkout. Your personal keybinds, monitor scale, palette, weather location, and tokens are preserved, and a full backup path is printed before writing:

```sh
python3 dots/hyprland/apply-material.py --check
python3 dots/hyprland/apply-material.py
```

For custom Material password shapes and animated lock-screen transitions, build the optional native Hyprlock patch (stock `hyprlock` stays as automatic fallback):

```sh
bash dots/hyprland/tools/build-material-lock.sh
```

See also: [Installer & Rollback](installers/let/README.md) · [Manual Setup](docs/INSTALL.md) · [Upgrade Guide](changelog.md#upgrading-to-v310) · [Desktop Manual](dots/hyprland/README.md)

</details>

---

<a id="desktop"></a>
## 01 · The Desktop — Hyprland, Waybar & Let Settings

<img src="docs/assets/let-controls.svg" alt="Waybar modules, shortcut picker, Focus dial, Clips timeline and Server card" width="100%">

### Rich Dashboards & Privacy-First Telemetry

All desktop analytics live **strictly on your machine** in local SQLite/JSON state. No window titles, URLs, typed characters, or socket endpoints are ever logged or uploaded.

<table>
  <tr>
    <td width="50%" valign="top">
      <a href="docs/assets/let-activity.png"><img src="docs/assets/let-activity.png" width="100%" alt="App Activity dashboard in Sage palette"></a>
      <br><br>
      <strong>App Activity</strong><br>
      Filter foreground usage by application across day, week, month, or year with a 7 × 24 heatmap, bars, calendar, and line views. Shares hourly aggregates with the transparent desktop widget.
    </td>
    <td width="50%" valign="top">
      <a href="docs/assets/let-keys.png"><img src="docs/assets/let-keys.png" width="100%" alt="Key Stats dashboard in Lavender palette"></a>
      <br><br>
      <strong>Key Stats</strong><br>
      Track hourly keystroke totals, busiest hour, personal records, and daily streaks. Automatically pauses on screen lock and stores counts only — never key identities or text.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <a href="docs/assets/let-network.png"><img src="docs/assets/let-network.png" width="100%" alt="Ethernet World Map with offline country estimates"></a>
      <br><br>
      <strong>Ethernet World Map &amp; LARP</strong><br>
      Dotted world map visualizing active &amp; recent TCP connections with live transfer rates. Uses offline DB-IP + Natural Earth lookups (no packet capture) and includes <strong>LARP</strong> simulation mode.
    </td>
    <td width="50%" valign="top">
      <a href="docs/assets/let-settings-v3.webp"><img src="docs/assets/let-settings-v3.webp" width="100%" alt="Let Settings with collapsible accordion sidebar in Sage palette"></a>
      <br><br>
      <strong>Let Settings (<kbd>Super</kbd> + <kbd>I</kbd>)</strong><br>
      Collapsible accordion sidebar organized into <strong>Desktop</strong>, <strong>System</strong>, <strong>Input</strong>, <strong>Services</strong>, and <strong>About</strong>. Bilingual EN/RU instant search, drag-and-drop Waybar editor, per-monitor scaling, Pacman/AUR checker, local ZIP backups, and interactive 3D hardware views.
    </td>
  </tr>
</table>

<a id="3d-models"></a>
### Interactive 3D Hardware & Peripheral Studio

Built directly into GTK 3 `GLArea` using **pure GLSL 3.30 raymarched SDF shaders** (`studio.frag` + 8 device shaders) with zero external 3D engines or mesh files. Every model dynamically adopts your active palette, responds to drag-to-rotate, scroll-to-zoom, and keyboard controls, and falls back gracefully on non-GL displays.

<a href="docs/assets/let-3d-hardware.webp">
  <img src="docs/assets/let-3d-hardware.webp" width="100%" alt="About System 3D GLSL hardware models: GPU, Motherboard, CPU, RAM and NVMe Storage">
</a>

<br>

<a href="docs/assets/let-3d-peripherals.webp">
  <img src="docs/assets/let-3d-peripherals.webp" width="100%" alt="3D peripheral models for Logitech G435, FIFINE AM8, Attack Shark R5 Ultra and interactive Keychron Q11 shortcut visualizer">
</a>

<table>
  <tr>
    <td width="50%" valign="top">
      <strong>About System · 5 Interactive Hardware Shaders</strong><br>
      Inspect live host specs alongside rotatable 3D models of your <strong>GPU</strong>, <strong>Motherboard</strong>, <strong>CPU</strong>, <strong>RAM</strong>, and <strong>NVMe Storage</strong> — hover component chips (fans, heatsink, PCIe, VRM, LGA pads, M-key) to spotlight parts directly on the shader.
    </td>
    <td width="50%" valign="top">
      <strong>Waybar &amp; Settings · 3D Peripherals + Split Keyboard</strong><br>
      Click the headset or mic icons in Waybar for rotating <strong>Logitech G435</strong> (battery ring + playback mixer) and <strong>FIFINE AM8</strong> (gain &amp; mute) cards. Tune <strong>Attack Shark R5 Ultra</strong> profiles &amp; side buttons, and map shortcuts visually on an interactive <strong>Keychron Q11</strong>.
    </td>
  </tr>
</table>

### Highlights Across the Shell

| Subsystem | Capabilities |
| :--- | :--- |
| **12 Color Palettes &amp; Wallpapers** | Monochrome, Sage, Forest, Ocean, Lavender, Sand, Burgundy, Copper, Lagoon, Indigo, Plum, Lime. Browse local collections (<kbd>Super</kbd> + <kbd>W</kbd>), apply grayscale or palette tint, or loop muted local video wallpapers via `mpvpaper`. |
| **Desktop &amp; Lock Widgets** | Transparent Cairo surfaces (zero clunky card backgrounds) per monitor with move, uniform scale, and rotation: Analog &amp; Bubble clocks, Calendar, Weather, MPRIS Music Player with scalloped local art, CAVA Equalizer, CPU/GPU/GPU Temp/RAM/Disk/Battery, Uptime Dial, Mirrored Network Graph, GitHub Contributions + Commits, App Activity, and animated Material You shapes. |
| **Interactive 3D Hardware &amp; Input** | **About System** hardware overview with custom GLSL 3D models (GPU, CPU, RAM, NVMe, motherboard); **Keychron Q11** interactive shortcut visualizer + 29 Let tool presets; **Attack Shark R5 Ultra** mouse profiles &amp; 3D preview; **Logitech G435** wireless headset 3D charge card + mixer; **FIFINE** 3D microphone preview &amp; input controls. |
| **Waybar &amp; System Drawer** | Hover-aware pill bar with per-control click animations (rolling clock digits, swinging bell, rebounding power icon). Right-anchored System Drawer &amp; Notification Center with horizontal drag / two-finger swipe-to-dismiss, Quick Settings, Focus (15/25/50m Pomodoro + timer/stopwatch), Audio Mixer, Wi-Fi, BlueZ Bluetooth pairing, Battery/Power Profiles, and Clipboard History (<kbd>Super</kbd> + <kbd>C</kbd>) with image previews &amp; pins. |
| **SDDM &amp; Hyprlock** | Matching Material shape-to-dot password feedback in both SDDM login theme and optional patched Hyprlock renderer, plus independent lock-screen widget layouts. |

<details>
<summary><strong>Essential Desktop Shortcuts</strong> · Full reference in <a href="dots/hyprland/README.md#keys">dots/hyprland/README.md</a></summary>

<br>

| Shortcut | Action |
| :--- | :--- |
| <kbd>Super</kbd> + <kbd>I</kbd> | Open **Let Settings** |
| <kbd>Super</kbd> + <kbd>D</kbd> | Application Launcher (monitor-aware) |
| <kbd>Super</kbd> + <kbd>W</kbd> / <kbd>Super</kbd> + <kbd>Shift</kbd> + <kbd>W</kbd> | Wallpaper Picker / Palette Switcher |
| <kbd>Super</kbd> + <kbd>C</kbd> | Clipboard History (text, images &amp; pinned entries) |
| <kbd>Super</kbd> + <kbd>Shift</kbd> + <kbd>S</kbd> | **Screenshot Studio** (select region &amp; annotate) |
| <kbd>Print</kbd> | Quick region screenshot to clipboard |
| <kbd>Super</kbd> + <kbd>Shift</kbd> + <kbd>R</kbd> | **Let Clips** — record focused display &amp; open editor |
| <kbd>Ctrl</kbd> + <kbd>Print</kbd> | **Let Clips** — record selected region |
| <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>Print</kbd> | **Let Clips** — open clip or record with system audio |
| <kbd>Super</kbd> + <kbd>L</kbd> | Lock session (Hyprlock + live lock widgets) |

</details>

---

<a id="capture"></a>
## 02 · Capture, Mark Up & Export

<table>
  <tr>
    <td width="54%" valign="middle">
      <a href="docs/assets/let-studio.png"><img src="docs/assets/let-studio.png" width="100%" alt="Screenshot Studio editor with arrow, oval and palette frame"></a>
    </td>
    <td valign="top">
      <h3>Screenshot Studio</h3>
      <p>
        Press <kbd>Super</kbd> + <kbd>Shift</kbd> + <kbd>S</kbd> to capture any region into a fast native GTK/Cairo editor:
      </p>
      <ul>
        <li>Pen, marker, arrows, rectangles, ovals, text labels &amp; crop</li>
        <li><strong>Cover</strong> (opaque redaction), blur, or pixelate sensitive areas</li>
        <li><strong>Frame</strong> mode with rounded corners, shadow &amp; active palette gradient</li>
        <li>Undo/Redo, <kbd>Ctrl</kbd> + <kbd>C</kbd> copy, <kbd>Ctrl</kbd> + <kbd>S</kbd> save PNG</li>
      </ul>
      <h3><a href="dots/hyprland/README.md#let-clips--screen-recording-and-video-editor">Let Clips</a></h3>
      <p>
        Start recording with <kbd>Super</kbd> + <kbd>Shift</kbd> + <kbd>R</kbd>, stop via shortcut or <strong>● REC</strong> in Waybar, then scrub, set <strong>I / O</strong> trim points, crop, mute, and export crisp <strong>MP4</strong> or <strong>GIF</strong>. Originals stay in <code>Videos/Recordings</code>.
      </p>
    </td>
  </tr>
</table>

---

<a id="jetbrains"></a>
## 03 · Inside JetBrains — 13 Independent Plugins

Every plugin installs standalone with zero inter-plugin dependencies: download its ZIP directly and use **Settings → Plugins → ⚙ → Install Plugin from Disk…**.
The 11 **Let** plugins target **2026.2+** (build 262); **Docker Build** and **License Header** target **2025.3+** (build 253).

<table>
  <tr>
    <td width="63%" valign="top">
      <a href="docs/assets/let-network.webp"><img src="docs/assets/let-network.webp" width="100%" alt="Let Project Map 2.0 force-directed graph"></a>
      <br><br>
      <strong><a href="apps/jetbrains/project-map/README.md">Let Project Map 2.0</a></strong> &nbsp;·&nbsp; <a href="apps/jetbrains/project-map/dist/let-project-map-2.0.0.zip"><code>ZIP ↓</code></a><br>
      Explore up to <strong>6,000 files</strong> and 30,000 links as an interactive force-directed graph or spiral. Drag nodes, filter paths, focus 1–3 hops around any file, hide isolated nodes, and export PNG.
    </td>
    <td width="37%" valign="top">
      <a href="docs/assets/let-poster.webp"><img src="docs/assets/let-poster.webp" width="100%" alt="Let Code Poster 2400x3200 export"></a>
      <br><br>
      <strong><a href="apps/jetbrains/code-poster/README.md">Let Code Poster</a></strong> &nbsp;·&nbsp; <a href="apps/jetbrains/code-poster/dist/let-code-poster-1.0.0.zip"><code>ZIP ↓</code></a><br>
      Turn up to 12 curated code excerpts from any folder into a print-ready <strong>2400 × 3200 PNG</strong> in Lavender, Sage, or Paper.
    </td>
  </tr>
</table>

<div align="center">
  <a href="apps/jetbrains/code-replay/demo/commit-replay.mp4">
    <img src="apps/jetbrains/code-replay/demo/preview.png" width="84%" alt="Let Code Replay video preview">
  </a>
  <p>
    <strong><a href="apps/jetbrains/code-replay/README.md">Let Code Replay 2.3</a></strong> &nbsp;·&nbsp; <a href="apps/jetbrains/code-replay/dist/let-code-replay-2.3.0.zip"><code>ZIP ↓</code></a><br>
    Reconstruct smooth animated typing videos from a selection, an entire project, or Git commit diffs — rendered directly to H.264 MP4 via local FFmpeg without screen recording.<br>
    Demos: <a href="apps/jetbrains/code-replay/demo/code-replay.mp4">Typing MP4</a> · <a href="apps/jetbrains/code-replay/demo/project-replay.mp4">Project MP4</a> · <a href="apps/jetbrains/code-replay/demo/commit-replay.mp4">Commit Diff MP4</a>
  </p>
</div>

<table>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/assets/let-snippet.webp" width="100%" alt="Let Screenshot code render">
      <br><br>
      <strong><a href="apps/jetbrains/screenshot/README.md">Let Screenshot</a></strong> &nbsp;·&nbsp; <a href="apps/jetbrains/screenshot/dist/let-screenshot-1.0.0.zip"><code>ZIP ↓</code></a><br>
      Render selected code in your exact editor theme — stripped of diagnostics and inlay hints — directly to clipboard or PNG.
    </td>
    <td width="50%" valign="top">
      <img src="docs/assets/let-card.webp" width="100%" alt="Let Commit Cards 1200x630 card">
      <br><br>
      <strong><a href="apps/jetbrains/commit-cards/README.md">Let Commit Cards</a></strong> &nbsp;·&nbsp; <a href="apps/jetbrains/commit-cards/dist/let-commit-cards-1.0.0.zip"><code>ZIP ↓</code></a><br>
      Generate a clean <strong>1200 × 630</strong> shareable summary card for any local commit with subject, author, date, hash, and diff stats.
    </td>
  </tr>
</table>

<img src="docs/assets/let-workbench.svg" alt="Project tree with file sizes, Markdown export, Docker Build and License Header" width="100%">

### Complete Plugin Catalog

| Plugin | Version | IDE | What It Does | Download |
| :--- | :---: | :---: | :--- | :---: |
| **[Let Project Map](apps/jetbrains/project-map/README.md)** | `2.0.0` | `2026.2+` | Force graph &amp; spiral up to 6,000 files, 1–3 hop focus, PNG export | [ZIP ↓](apps/jetbrains/project-map/dist/let-project-map-2.0.0.zip) |
| **[Let Code Replay](apps/jetbrains/code-replay/README.md)** | `2.3.0` | `2026.2+` | Animated typing H.264 videos from selection, project, or Git diff | [ZIP ↓](apps/jetbrains/code-replay/dist/let-code-replay-2.3.0.zip) |
| **[Let Git Galaxy](apps/jetbrains/git-galaxy/README.md)** | `1.0.0` | `2026.2+` | Visual map of up to 500 local commits, merges, branches, tags &amp; SHA copy | [ZIP ↓](apps/jetbrains/git-galaxy/dist/let-git-galaxy-1.0.0.zip) |
| **[Let Build Monitor](apps/jetbrains/build-monitor/README.md)** | `1.0.2` | `2026.2+` | Live build timer, warnings/errors, slowest stage &amp; 100-run history | [ZIP ↓](apps/jetbrains/build-monitor/dist/let-build-monitor-1.0.2.zip) |
| **[Let Port Manager](apps/jetbrains/port-manager/README.md)** | `1.0.0` | `2026.2+` | Local TCP/UDP sockets, PIDs &amp; project working dirs (Linux `iproute2`) | [ZIP ↓](apps/jetbrains/port-manager/dist/let-port-manager-1.0.0.zip) |
| **[Let Code Poster](apps/jetbrains/code-poster/README.md)** | `1.0.0` | `2026.2+` | Printable 2400 × 3200 code poster in Lavender, Sage, or Paper | [ZIP ↓](apps/jetbrains/code-poster/dist/let-code-poster-1.0.0.zip) |
| **[Let Screenshot](apps/jetbrains/screenshot/README.md)** | `1.0.0` | `2026.2+` | Clean syntax-highlighted code snapshots without IDE clutter | [ZIP ↓](apps/jetbrains/screenshot/dist/let-screenshot-1.0.0.zip) |
| **[Let Commit Cards](apps/jetbrains/commit-cards/README.md)** | `1.0.0` | `2026.2+` | 1200 × 630 visual cards from local Git commits | [ZIP ↓](apps/jetbrains/commit-cards/dist/let-commit-cards-1.0.0.zip) |
| **[Let File Size](apps/jetbrains/file-size/README.md)** | `1.0.0` | `2026.2+` | Inline file sizes &amp; background folder totals in Project view | [ZIP ↓](apps/jetbrains/file-size/dist/let-file-size-1.0.0.zip) |
| **[Let Icons](apps/jetbrains/icons/README.md)** | `2.0.0` | `2026.2+` | Native JetBrains file &amp; folder icons rendered in crisp grayscale | [ZIP ↓](apps/jetbrains/icons/dist/let-icons-2.0.0.zip) |
| **[Let Project Tree](apps/jetbrains/project-tree/README.md)** | `1.0.0` | `2026.2+` | Copy any folder hierarchy as clean ASCII text or Markdown | [ZIP ↓](apps/jetbrains/project-tree/dist/let-project-tree-1.0.0.zip) |
| **[Docker Build](apps/jetbrains/docker-build/README.md)** | `1.3.0` | `2025.3+` | Pick any Dockerfile in project, build in context &amp; optionally push | [ZIP ↓](apps/jetbrains/docker-build/dist/docker-build-1.3.0.zip) |
| **[License Header](apps/jetbrains/license-header/README.md)** | `1.0.0` | `2025.3+` | Preview &amp; apply license headers to files or projects with full Undo | [ZIP ↓](apps/jetbrains/license-header/dist/license-header-1.0.0.zip) |

---

<a id="mobile"></a>
## 04 · In Your Pocket & On Your Wrist

<img src="docs/assets/let-mobile.svg" alt="LetWidgets 4.8 Android widgets overview" width="100%">

### [LetWidgets 4.8 · Android 8+](apps/android/letwidgets/README.md) &nbsp;·&nbsp; [Download Standalone APK ↓](apps/android/letwidgets/dist/LetWidgets-4.8-standalone.apk)

Pure native Android widgets built with **zero ads, zero analytics, and zero third-party libraries**. Every one of the 8 widget types supports **10 Material-inspired surface shapes** (`Rounded`, `Circle`, `Capsule`, `Arch`, `Pebble`, `Soft star`, `Bloom`, `Scallop`, `Clover`, `Flower`).

| Widget | Default Size | Highlights |
| :--- | :---: | :--- |
| **Stretch Clock** | `4 × 2` | Independently stretches bundled **Let Display** glyphs across width &amp; height; tap opens alarms |
| **Pixel Analog Clock** | `2 × 2+` | Native live **Minimal**, **Numeral**, and **Outline** faces with smooth 60-tick dials |
| **Material Weather** | `1 × 2` / `2 × 1+` | 1–2 cities via Open-Meteo (no GPS needed), invisible left/center/right touch zones, 6-hour forecast |
| **Photos** | `2 × 2+` | Private album copies (no gallery permission), monochrome toggle, timed rotation, invisible edge navigation, **ZIP import &amp; export** |
| **GitHub + Server** | `4 × 2` | 26-week contribution calendar + live TCP server reachability &amp; timestamps |
| **Contributions** | `2 × 1` | Compact 26-week (182-day) GitHub activity grid with tap-to-refresh |
| **GitHub Streak** | `1 × 1` | Consecutive active contribution days with grace-for-today &amp; cached indicators |
| **Code / Life** | `2 × 1` | One-tap app-owned Do Not Disturb rule that silences notifications without touching media volume |

<br>

<table>
  <tr>
    <td width="24%" align="center" valign="middle">
      <img width="180" src="apps/wear-os/watchfaces/bubble/src/main/res/drawable/preview.png" alt="Let Bubble Arcs 1.5 Wear OS watch face">
    </td>
    <td valign="middle">
      <h3>Let Bubble Arcs 1.5 · Wear OS 4+</h3>
      <p>
        Expressive tilted bubble digits framed by <strong>four curved outer arc complications</strong> and <strong>two side slots</strong>. Ultra-clean thin outlines keep every complication legible in low-power always-on display mode. Verified across all 1,440 minutes of the day.
      </p>
      <p>
        <a href="apps/wear-os/watchfaces/dist/Let-Bubble-Arcs-1.5.apk"><strong>Download APK ↓</strong></a> &nbsp;·&nbsp;
        <a href="apps/wear-os/watchfaces/README.md">Watch Setup &amp; Build Guide</a>
      </p>
    </td>
  </tr>
</table>

<a id="on-your-phone-and-watch"></a>
<a id="на-часы-wear-installer-2"></a>
<details>
<summary><strong>Step-by-step: Install Let Bubble Arcs via Wear Installer 2</strong></summary>

<br>

1. Install [Wear Installer 2](https://play.google.com/store/apps/details?id=org.freepoc.wearinstaller2) on your Android phone and save `Let-Bubble-Arcs-1.5.apk` to `Downloads`.
2. Connect phone and watch to the same Wi-Fi network. On the watch, enable **Developer options → ADB debugging → Wireless debugging**.
3. Enter the watch's IP address in Wear Installer 2, choose **Pair with watch → Enable**, and tap **Pair new device** on the watch.
4. Enter the pairing code and pairing port separated by a space and wait for pairing to complete.
5. Return to the watch's main Wireless Debugging screen and enter the **connection port** shown beside its IP (different from the pairing port).
6. Select **Custom APK → `Let-Bubble-Arcs-1.5.apk` → Install**.
7. Pick **Let Bubble Arcs** from the watchface selector and customize its six complication slots. You can turn Wireless Debugging off afterward.

Reference: [Wear Installer 2 Developer Guide](https://freepoc.org/wear-installer-2-help-page/)

</details>

---

<a id="browser"></a>
## 05 · A Quieter Browser — Firefox 140+

<table>
  <tr>
    <td width="64%" valign="top">
      <a href="docs/assets/let-index.webp"><img src="docs/assets/let-index.webp" width="100%" alt="Let Startpage new tab in Lavender"></a>
      <br><br>
      <strong><a href="apps/firefox/startpage/README.md">Let Startpage</a></strong> &nbsp;·&nbsp; <a href="apps/firefox/startpage/dist/let-startpage-0.1.0.zip"><code>ZIP ↓</code></a><br>
      Calm monochrome new tab featuring a live clock, 3 switchable search engines, quick shortcuts, local task checklist, and a 25-minute Focus timer synchronized across browser tabs.
    </td>
    <td width="36%" valign="top">
      <a href="docs/assets/let-popup.webp"><img src="docs/assets/let-popup.webp" width="100%" alt="Let YouTube popup toggles"></a>
      <br><br>
      <strong><a href="apps/firefox/youtube/README.md">Let YouTube</a></strong> &nbsp;·&nbsp; <a href="apps/firefox/youtube/dist/let-youtube-1.0.0.zip"><code>ZIP ↓</code></a><br>
      Hides Shorts out of the box with independent switches for home feed, recommendations, live chat, comments, end cards, or a one-click <strong>Focus</strong> preset.
    </td>
  </tr>
</table>

> Both extensions work with or without a Let browser theme. See [apps/firefox/README.md](apps/firefox/README.md) for temporary preview loading &amp; build instructions.

---

<a id="server-agent"></a>
## 06 · Let Server Agent — Zero-Dependency Host & Docker Telemetry

A tiny, **strictly read-only** Python 3.12 Alpine container (`apps/server/agent/`) that feeds live server metrics straight into Waybar and desktop widgets via authenticated JSON (`GET /api/v1/status`):

- **Metrics:** Hostname, OS/kernel, uptime, load average, per-core CPU &amp; temperatures, RAM/swap, mounted disks, RX/TX network throughput, and running/paused/stopped Docker containers (Compose project, service, health, ports).
- **Security:** `read_only: true`, `no-new-privileges`, `GET`-only endpoints, `chmod 600` Bearer token (or Docker secret / `pass` command), plus SSH tunnel &amp; VPN support.
- **No Git needed on server:** Package an offline tarball (`image.tar` + compose + `manage.py`) with `python3 apps/server/agent/package.py`.

```sh
# On your server
cd apps/server/agent && python3 manage.py init && python3 manage.py up

# Pair your desktop Waybar in one command (prompts for token securely)
python3 ~/.config/waybar/server_status.py --pair http://server.example.org:8787
```

Read the full deployment &amp; hardening guide in [apps/server/agent/README.md](apps/server/agent/README.md).

---

<a id="themes"></a>
## 07 · Seven Shades of Monochrome

<img src="docs/assets/let-themes.svg" alt="Seven monochrome themes for CLion, RustRover, Zen, Firefox, Telegram, Discord and Spotify" width="100%">

Near-black graphite surfaces paired with restrained grays — while intentionally preserving syntax highlighting, diagnostics, and album art.

| Application | Style Highlights | Ready-to-Use Artifact | Guide |
| :--- | :--- | :--- | :---: |
| **CLion** | Graphite Islands UI + editor scheme keeping full language &amp; diagnostic colors | [`Monochrome-Dark.zip`](themes/clion/dist/Monochrome-Dark.zip) · [`.icls`](themes/clion/dist/Monochrome-Dark.icls) | [Docs](themes/clion/README.md) |
| **RustRover** | Graphite Islands UI tailored for Rust workflows &amp; semantic highlighting | [`Monochrome-Dark-RustRover.zip`](themes/rustrover/dist/Monochrome-Dark-RustRover.zip) · [`.icls`](themes/rustrover/dist/Monochrome-Dark-RustRover.icls) | [Docs](themes/rustrover/README.md) |
| **Zen Browser** | Minimal browser chrome + site themes for Google, GitHub, YouTube &amp; ChatGPT | [`Monochrome-Dark-Zen.zip`](themes/zen/dist/Monochrome-Dark-Zen.zip) | [Docs](themes/zen/README.md) |
| **Firefox** | Clean `userChrome.css` / `userContent.css` + site stylesheets | [`Monochrome-Dark-Firefox.zip`](themes/firefox/dist/Monochrome-Dark-Firefox.zip) | [Docs](themes/firefox/README.md) |
| **Telegram** | Desktop `.tdesktop-theme` &amp; Android `.attheme` monochrome chat bubbles | [`Desktop`](themes/telegram/dist/Monochrome-Dark.tdesktop-theme) · [`Android`](themes/telegram/dist/Monochrome-Dark-Android-1.1.attheme) | [Docs](themes/telegram/README.md) |
| **Discord** | Standalone monochrome CSS theme for Vencord &amp; Vesktop | [`Let.theme.css`](themes/discord/dist/Let.theme.css) | [Docs](themes/discord/README.md) |
| **Spotify** | Spicetify graphite palette with silver play button &amp; rounded cards | [`Let-Spicetify.zip`](themes/spotify/dist/Let-Spicetify.zip) | [Docs](themes/spotify/README.md) |

---

<a id="repository-map"></a>
## 08 · Repository Map & Developer Tooling

```text
Homelet/
├── dots/hyprland/              # Hyprland Lua config, Waybar, Let Settings, Widgets, Studio, Clips, SDDM
│   ├── config/                 #   hypr/material/, waybar/, kitty/, fuzzel/, mako/, sddm/, fontconfig/
│   ├── tools/                  #   Hyprlock Material patch, Waybar CFFI motion, network atlas builder
│   ├── tests/                  #   50+ isolated unit & GTK tests (zero live-session side effects)
│   └── apply-material.py       #   Non-destructive visual updater with SHA-256 conflict detection & rollback
├── apps/
│   ├── jetbrains/              # 13 standalone IDE plugins + offline build.py & shared modules
│   ├── android/letwidgets/     # LetWidgets 4.8 Android app, pure-Java tests & standalone builder
│   ├── wear-os/watchfaces/     # Let Bubble Arcs 1.5 Wear OS watch face & layout verifier
│   ├── firefox/                # Let Startpage & Let YouTube WebExtensions + smoke tests
│   └── server/agent/           # Read-only Python/Docker telemetry agent, CLI manager & packager
├── themes/                     # 7 monochrome themes (src/ or chrome/ + prebuilt dist/)
├── installers/let/             # Interactive installer wizard, declarative JSON plans & rollback tests
├── scripts/                    # check.py (full repo integrity check) & build-themes.py
├── docs/                       # INSTALL.md, DEVELOPMENT.md, REPOSITORY.md, RELEASING.md & assets/
├── AGENTS.md                   # AI agent memory & architecture rules (+ dots/hyprland/AGENTS.md)
├── changelog.md                # Release history & upgrade guides
├── install.sh / let.py         # Primary entry points (homelet.py kept for compatibility)
```

<details>
<summary><strong>Verification &amp; Build Commands</strong> · Full details in <a href="docs/DEVELOPMENT.md">docs/DEVELOPMENT.md</a></summary>

<br>

```sh
# Validate all public files, relative links, JSON/XML, shell scripts & APK checksums
python3 scripts/check.py

# Rebuild all 7 themes into their dist/ directories
python3 scripts/build-themes.py

# Run core test suites (safe, isolated, no live desktop changes)
python3 installers/let/tests/test_installer.py
python3 -m unittest discover -s apps/server/agent/tests
python3 apps/android/letwidgets/tests/run.py
python3 dots/hyprland/tests/test_settings.py
python3 dots/hyprland/tests/test_material.py
```

</details>

| Documentation | Purpose |
| :--- | :--- |
| [Repository Structure](docs/REPOSITORY.md) | Directory layout, Git policy, legacy migration &amp; Let rebranding notes |
| [Development &amp; Tests](docs/DEVELOPMENT.md) | Building themes, JetBrains plugins, Firefox add-ons, Android APKs &amp; running tests |
| [Manual Installation](docs/INSTALL.md) | Step-by-step setup without the automated wizard |
| [Releasing](docs/RELEASING.md) | Tagging rules, Android signing secrets &amp; GitHub Release checklist |
| [Agent Guidelines](AGENTS.md) | Rules &amp; architecture memory for AI coding agents ([Hyprland handbook](dots/hyprland/AGENTS.md)) |
| [Contributing](CONTRIBUTING.md) | Style philosophy, monochrome conventions &amp; PR checklist |

---

## ✦ Inspiration, Credits & Licensing

- **[Serpantinum](https://github.com/ilyamiro/serpantinum)** by **Illia Miroshnichenko** inspired the full weather layout, App Activity day-by-hour view, expandable settings ergonomics, and contributed the two bundled click WAV sounds ([sources &amp; hashes](dots/hyprland/config/waybar/SERPANTINUM-SOURCES.txt) · [AGPL-3.0-or-later](dots/hyprland/config/waybar/SERPANTINUM-LICENSE.md)).
- **Visual Language:** [Material 3](https://m3.material.io/), Google Pixel widgets, and [end-4's Hyprland dots](https://github.com/end-4/dots-hyprland).
- **Data &amp; Cartography:** Weather via [Open-Meteo](https://open-meteo.com/) (CC BY 4.0), offline IP geolocation via [DB-IP](https://db-ip.com/), maps via [Natural Earth](https://www.naturalearthdata.com/) ([network notices](dots/hyprland/config/waybar/NETWORK-SOURCES.txt)).
- **Licensing:** The desktop shell (`dots/hyprland`) is licensed under **[MIT](dots/hyprland/LICENSE)**. Bundled fonts, shapes, audio assets, and standalone apps carry their own licenses; there is no single blanket license for the entire monorepo.

<div align="center">
  <br>
  <sub>✦ &nbsp; <a href="#ecosystem">Back to top</a> &nbsp;·&nbsp; <a href="changelog.md">Changelog</a> &nbsp;·&nbsp; <a href="README.md">Classic README</a> &nbsp; ✦</sub>
</div>
