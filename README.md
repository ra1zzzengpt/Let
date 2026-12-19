<p align="center">
  <img src="docs/assets/let-hero.svg" alt="Let — Make yourself at home." width="1200">
</p>

<p align="center">
  <b>A personal collection of desktop configurations, application themes and small companion apps.</b><br>
  Dark surfaces, expressive shapes, useful widgets — made for everyday use.
</p>

<p align="center">
  <a href="#start-here">Get started</a> ·
  <a href="#the-desktop">Desktop</a> ·
  <a href="#explore-the-repository">Explore</a> ·
  <a href="#on-your-phone-and-watch">Phone &amp; watch</a> ·
  <a href="CONTRIBUTING.md">Contribute</a>
</p>

---

## The desktop

Let's Hyprland environment takes inspiration from **Pixel Material You**:
soft geometry, readable typography, muted colors and a desktop you can arrange
yourself. Monochrome is the starting point; Sage, Forest, Ocean, Lavender and
Sand give the same environment a different mood.

| Make it yours | What you can do |
| :--- | :--- |
| **Let Settings** | Change display scale, choose colors, place widgets and show, hide or reorder Waybar modules while the desktop is running. |
| **Desktop widgets** | Arrange a Bubble clock, weather, audio visualizer, CPU, GPU, memory, storage and battery widgets per screen. |
| **Shapes with personality** | Add quiet geometric accents or moving stars, flowers, ribbons, orbits and more. All follow your palette. |
| **Your lock screen** | Move the clock, labels and password field; add the same widgets in a separate layout. Native Hyprlock handles authentication. |
| **Wallpaper collection** | Browse local folders with a compact carousel, search and favorites. Keep original colors, go grayscale or match your current scheme. |
| **Let Clips** | Record a region or display, trim and crop the video, then export MP4 or GIF. Open with `Ctrl + Shift + Print`. |
| **Focus & notifications** | Start a Pomodoro from the Waybar clock. Click the bell to search notifications grouped by app, or right-click for Do Not Disturb. |
| **A coherent shell** | Waybar controls, window animations, SDDM styling and a staged lock transition complete the environment. |

<details>
<summary><b>Preview Let Settings · Sage</b></summary>

Preview captured before the rename; the current Settings window is named Let.

![Settings appearance page in the Sage palette](docs/assets/settings.png)

</details>

**Open Settings with `Super + I` or from the power menu.**
Use `Super + W` for wallpapers and `Super + Shift + W` for quick palette selection.

[Desktop setup, controls and implementation notes →](dots/hyprland/README.md)

## Explore the repository

This repository is more than a dotfiles archive. Each component has its own
sources, documentation and, where applicable, installable artifacts. Use the
whole collection or pick the pieces you want.

| Area | Components | Documentation |
| :--- | :--- | :--- |
| **Linux desktop** | Hyprland · Waybar · Kitty · Fuzzel · Mako · SDDM · Settings | [Desktop](dots/hyprland/README.md) |
| **JetBrains themes** | CLion and RustRover themes, with familiar syntax highlighting | [CLion](themes/clion/README.md) · [RustRover](themes/rustrover/README.md) |
| **JetBrains plugins** | Monochrome file icons, code screenshots, project trees, [typing videos](apps/jetbrains/code-replay/demo/code-replay.mp4), Git replay and commit cards | [Install individual plugins](apps/jetbrains/README.md) |
| **Browsers & websites** | Zen and Firefox styling, plus themes for frequently used sites | [Zen](themes/zen/README.md) · [Firefox](themes/firefox/README.md) |
| **Firefox extensions** | Distraction controls for YouTube and a local new-tab dashboard (preview) | [YouTube](apps/firefox/youtube/README.md) · [Startpage](apps/firefox/startpage/README.md) |
| **Messaging** | Telegram Desktop and Android · Discord via Vencord/Vesktop | [Telegram](themes/telegram/README.md) · [Discord](themes/discord/README.md) |
| **Music** | Spotify desktop via Spicetify | [Spotify](themes/spotify/README.md) |
| **Android widgets** | GitHub activity, weather, photos, live clocks and a Code / Life switch | [LetWidgets](apps/android/letwidgets/README.md) |
| **Wear OS** | Let Bubble, Pixel and Stretch watchfaces | [Watchfaces](apps/wear-os/watchfaces/README.md) |
| **Developer tools** | Server metrics agent, License Header and Docker Build IDE plugins | [Agent](apps/server/agent/README.md) · [License Header](apps/jetbrains/license-header/README.md) · [Docker Build](apps/jetbrains/docker-build/README.md) |
| **Installation** | Quick desktop setup, optional advanced mode, backups and restoration | [Let installer](installers/let/README.md) |

```text
Let/
├── dots/          Linux desktop and shell configuration
├── themes/        Application and website themes
├── apps/          Android, Wear OS, Firefox, JetBrains and server tools
├── installers/    Guided installation and restoration
├── scripts/       Repository checks and theme builds
└── docs/          Project structure and development guides
```

[Repository map →](docs/REPOSITORY.md) · [Manual installation →](docs/INSTALL.md)

## Start here

From the downloaded or cloned repository, run as your normal user:

```sh
bash install.sh
```

The installer opens with an ASCII LET banner and a ready-to-apply desktop plan.
There is one installer confirmation; sudo and package-manager prompts remain.
Set up GitHub, server and weather later in **Let Settings (Super+I)**.
Existing configuration is backed up before applying changes.

Use `bash install.sh --dry-run` to preview without changes, or
`bash install.sh --advanced` to choose additional themes, application profiles
and services. A fresh quick setup uses official Arch packages; an existing Zen
installation is detected automatically. Dependency installation supports
`pacman` and, for optional apps, `yay`.

The desktop targets **Arch Linux and Hyprland with Lua configuration support**.
Application themes and companion apps have their own requirements; check their
component guides before installing.

[Installation, dependencies and rollback →](installers/let/README.md)

<details>
<summary><b>Already using these dots?</b></summary>

The focused updater applies desktop changes to an existing Let installation
and makes a backup. It preserves personal configuration and checks for conflicts.

```sh
python3 dots/hyprland/apply-material.py --check
python3 dots/hyprland/apply-material.py
```

For the custom password shapes, animated lock transition and faster lock-widget
refresh, build the local Hyprlock renderer:

```sh
bash dots/hyprland/tools/build-material-lock.sh
```

The system Hyprlock remains available as a fallback.
[Read the desktop guide](dots/hyprland/README.md) for details.

</details>

## On your phone and watch

The source now uses the **Let** name. Bundled signed APKs are earlier releases
and still display **Homelet** (or **DevWidgets**); new Let builds require the
original signing keys. Existing application IDs and user data remain compatible.

**LetWidgets 4.8** brings GitHub activity, weather, photos, live clocks and
server status to your Android home screen in a Pixel-inspired monochrome style.
Configure your own account, cities and server in the app, then add the widgets.
The Code / Life switch uses Android's Do Not Disturb access.

[Download LetWidgets](apps/android/letwidgets/dist/LetWidgets-4.8-standalone.apk) · [App guide](apps/android/letwidgets/README.md)

**Let Bubble 1.2** is a Wear OS 4+ watchface with large sculpted digits, six
configurable complication slots and outlined shapes in always-on mode. Bubble
installs as its own application alongside the older Pixel and Stretch variants.

[Download Let Bubble](apps/wear-os/watchfaces/dist/Homelet-Bubble-1.2.apk) · [Preview & build guide](apps/wear-os/watchfaces/README.md)

<a id="на-часы-wear-installer-2"></a>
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
6. Choose **Custom APK → Homelet-Bubble-1.2.apk → Install**.
7. Add **Homelet Bubble** (the bundled release) from the watchface picker, then edit its six complication
   slots. You can turn wireless debugging off afterward.

For later updates, check the current IP and connection port. Pairing is usually
retained. [Wear Installer 2 developer's guide](https://freepoc.org/wear-installer-2-help-page/).

</details>

## Build, improve, share

Let is a personal project under active development. The aim is a useful,
consistent daily environment; individual components may be at different stages
of maturity. Component documentation records their requirements and limitations.

```sh
python3 scripts/check.py
python3 scripts/build-themes.py
python3 -m unittest discover -s installers/let/tests
```

[Development guide](docs/DEVELOPMENT.md) · [Contribution guide](CONTRIBUTING.md) ·
[Widget authoring guide](AGENT.md)

Keep signing keys, personal profiles, credentials and build caches out of Git.
Licensing is component-specific: the desktop retains its [MIT license](dots/hyprland/LICENSE),
and bundled fonts include their own notices. No single license is declared for
the entire collection.
