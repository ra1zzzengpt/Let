<p align="center">
  <img src="docs/assets/let-hero.svg" alt="Let v2.0 — Make yourself at home. Arch Linux and Hyprland." width="100%">
</p>

<h1 align="center">Let · A personal desktop for Hyprland</h1>

<p align="center">
  Arrange a clock on one screen and a traffic graph on another.<br>
  Open a week of activity from Waybar. Draw on the result with <kbd>Super</kbd> + <kbd>Shift</kbd> + <kbd>S</kbd>.
</p>

<p align="center">
  <a href="#start-here"><b>Install</b></a>　✦　<a href="changelog.md"><b>What's new in 2.0</b></a>　✦　<a href="dots/hyprland/README.md"><b>Desktop guide</b></a>　✦　<a href="#on-your-phone-and-watch"><b>Android &amp; Wear OS</b></a>
</p>

<p align="center">
  <img src="docs/assets/let-widgets.png" alt="Scalloped analog clock in Lavender, hourly forecast in Ocean, GPU thermometer in Copper and mirrored traffic graph in Lagoon" width="100%">
</p>

<p align="center"><sub>Built with Hyprland, Waybar and GTK. Inspired by Pixel Material You and <a href="https://github.com/ilyamiro/serpantinum"><b>Serpantinum</b></a> by Illia Miroshnichenko.</sub></p>

## The desktop

### 01　·　A week in two views

<a href="docs/assets/let-activity.png"><img src="docs/assets/let-activity.png" alt="App Activity in Sage: a week of focus time, filterable by application" width="49%"></a>
<a href="docs/assets/let-keys.png"><img src="docs/assets/let-keys.png" alt="Key Stats in Lavender: a week of keyboard totals, a daily record and a streak" width="49%"></a>

**App Activity** shows where your time went. Pick an app, then follow a bright square down to the hour. **Key Stats** shows how much you typed. The counter keeps hourly totals, never the keys or text. Both panels open in the middle of the screen you clicked. Press <kbd>Esc</kbd> to put them away.

### 02　·　Where the connection goes

<p align="center">
  <a href="docs/assets/let-network.png"><img src="docs/assets/let-network.png" alt="Ethernet panel: a dotted world map with arcs between the configured home position and estimated destination countries" width="85%"></a>
</p>

Click **Ethernet** in Waybar. Bright dots follow recent TCP transfers; dim paths mark open connections. Country lookups happen offline. The arcs are estimates, not router traces. Look for the tiny **LARP** switch if you'd rather fill the map with simulated traffic. Wi-Fi still opens the network picker.

### 03　·　Capture, mark up, share

<p align="center">
  <a href="docs/assets/let-studio.png"><img src="docs/assets/let-studio.png" alt="Screenshot Studio with an arrow and circle highlighting one block of App Activity, inside a lavender gradient frame" width="85%"></a>
</p>

Press <kbd>Super</kbd> + <kbd>Shift</kbd> + <kbd>S</kbd> and drag out a region. **Screenshot Studio** lets you draw, highlight, label, blur, pixelate and crop. Use **Cover** for sensitive details and **Frame** for a rounded border in your palette. Copy with <kbd>Ctrl</kbd> + <kbd>C</kbd> or save a PNG with <kbd>Ctrl</kbd> + <kbd>S</kbd>.

<sub>Gallery: Let panels rendered with sample data. Select an image for the full-size view.</sub>

**Let Clips:** Ctrl+Print records a region, Super+Ctrl+Print records a display. Press again to edit.
Open the Waybar clock for **Focus**, or click the bell for **Notification Center**.

### 04　·　Make it yours

| Shortcut | Try this first |
| :--- | :--- |
| <kbd>Super</kbd> + <kbd>I</kbd> | **Let Settings** · Arrange Waybar modules, change display scale and lay out widgets per monitor. The lock screen has its own layout. |
| <kbd>Super</kbd> + <kbd>W</kbd> | **Wallpapers** · Search local folders and save favorites. Choose a muted video in Settings → Appearance. |
| <kbd>Super</kbd> + <kbd>Shift</kbd> + <kbd>W</kbd> | **Palettes** · Try Sage, Lavender, Lagoon or one of nine other schemes. The panels and widgets change together. |

<details>
<summary><b>Inside Let Settings</b> · Sage</summary>

Earlier preview, from before the name changed to Let.

![Settings appearance page with color palettes and wallpaper controls](docs/assets/settings.png)

</details>

## Start here

**Arch Linux · Hyprland with Lua support.** Run the installer as your normal user. `--dry-run` previews the plan without changing your desktop.

```sh
git clone https://github.com/ra1zzzengpt/Homelet.git
cd Homelet
bash install.sh --dry-run
bash install.sh
```

The installer backs up existing configuration before applying the plan. Use `bash install.sh --advanced` to choose themes, profiles and services. Set up weather, GitHub or server monitoring later in **Let Settings**.

**[Installer & rollback](installers/let/README.md)　↗　[Manual installation](docs/INSTALL.md)　↗　[Desktop reference](dots/hyprland/README.md)**

<details>
<summary><b>Already on v1.0?</b> · Update without reinstalling</summary>

From a checkout of the new version, review changes first. The desktop updater makes a backup and checks for conflicting local edits. It does not install packages. See the [v2.0 upgrade notes](changelog.md#upgrading-from-v10) for dependencies.

```sh
python3 dots/hyprland/apply-material.py --check
python3 dots/hyprland/apply-material.py
```

For custom password shapes, animated lock transitions and faster lock-widget refresh, build the local renderer with `bash dots/hyprland/tools/build-material-lock.sh`. System Hyprlock remains available as a fallback.

</details>

## On your phone and watch

<table>
  <tr>
    <td width="26%" align="center"><img src="apps/wear-os/watchfaces/bubble/src/main/res/drawable/preview.png" alt="Let Bubble Arcs watch face with four curved and two side complications" width="180"></td>
    <td>
      <b>Let Bubble Arcs 1.5　·　Wear OS 4+</b><br>
      Large tilted digits, four curved complications and two side slots. Fine outlines keep all six visible in always-on mode.<br><br>
      <a href="apps/wear-os/watchfaces/dist/Let-Bubble-Arcs-1.5.apk"><b>Download APK</b></a>　·　<a href="apps/wear-os/watchfaces/README.md">Watch guide</a>
    </td>
  </tr>
</table>

**LetWidgets 4.8　·　Android**<br>
Bring GitHub activity, server status, weather, photos and clocks to your home screen. Dev / Life uses Android's Do Not Disturb access.

[**Download APK**](apps/android/letwidgets/dist/LetWidgets-4.8-standalone.apk)　·　[Android guide](apps/android/letwidgets/README.md)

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
6. Choose **Custom APK → Let-Bubble-Arcs-1.5.apk → Install**.
7. Add **Let Bubble Arcs** from the watchface picker, then edit its six complication
   slots. You can turn wireless debugging off afterward.

For later updates, check the current IP and connection port. Pairing is usually
retained. [Wear Installer 2 developer's guide](https://freepoc.org/wear-installer-2-help-page/).

</details>

## Explore the repository

| Collection | Guides |
| :--- | :--- |
| **Desktop** | [Manual setup](docs/INSTALL.md) · [Hyprland & Waybar](dots/hyprland/README.md) · [Installer](installers/let/README.md) · [Write a widget](AGENT.md) |
| **Themes** | [Zen](themes/zen/README.md) · [Firefox](themes/firefox/README.md) · [Telegram](themes/telegram/README.md) · [CLion](themes/clion/README.md) · [RustRover](themes/rustrover/README.md) |
| **JetBrains plugins** | [Seven plugins](apps/jetbrains/README.md) · [Code Replay video](apps/jetbrains/code-replay/demo/commit-replay.mp4) |
| **Firefox extensions** | [YouTube](apps/firefox/youtube/README.md) · [Startpage](apps/firefox/startpage/README.md) |
| **More themes** | [Discord](themes/discord/README.md) · [Spotify](themes/spotify/README.md) |
| **Developer tools** | [Server agent](apps/server/agent/README.md) · [License Header](apps/jetbrains/license-header/README.md) · [Docker Build](apps/jetbrains/docker-build/README.md) |
| **Contribute** | [Repository map](docs/REPOSITORY.md) · [Development](docs/DEVELOPMENT.md) · [Contributing](CONTRIBUTING.md) |

## Inspiration & credits

**[Serpantinum](https://github.com/ilyamiro/serpantinum)** by **Illia Miroshnichenko** inspired the full weather layout and the day-by-hour view in App Activity. Let adapts those ideas to its own GTK and Cairo panels. The two bundled click sounds come directly from Serpantinum: [original sources and hashes](dots/hyprland/config/waybar/SERPANTINUM-SOURCES.txt) · [AGPL-3.0-or-later](dots/hyprland/config/waybar/SERPANTINUM-LICENSE.md).

- **Design:** [Material 3](https://m3.material.io/), Pixel and [end-4's Hyprland dots](https://github.com/end-4/dots-hyprland).
- **Data:** weather from [Open-Meteo](https://open-meteo.com/), IP geolocation by [DB-IP](https://db-ip.com/) and maps made with [Natural Earth](https://www.naturalearthdata.com/). [Network data notices](dots/hyprland/config/waybar/NETWORK-SOURCES.txt).
- **Licensing:** the [desktop license](dots/hyprland/LICENSE) is MIT. Bundled assets, fonts and other components have their own terms. There is no single license for the whole collection.

<p align="center"><sub>✦　<a href="#the-desktop">Back to the gallery</a>　·　<a href="changelog.md">Release notes</a>　✦</sub></p>
