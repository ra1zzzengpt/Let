<a id="v310"></a>
# Let v3.1.0 · Project graphs, build history and a quieter panel

Explore the files around a change, trace the merge that introduced it and see how long the next build takes. Let v3.1.0 adds three JetBrains plugins, a new graph in Project Map, and shared notification controls in Waybar.

## JetBrains

- **Project Map 2.0** adds a force-directed graph alongside Spiral. Select a file to explore one, two or three hops, drag nodes apart, filter by path, hide isolated files and export a PNG. The index scans up to 256 MiB and displays up to 6,000 files and 30,000 links. Imports and Markdown wiki links are hints, not a compiler dependency graph.
- **Git Galaxy** maps up to 500 local commits, with parent edges, merges, branches and tags. Search by author, date, subject or SHA. It needs Git on `PATH` and never fetches or checks out a revision.
- **Port Manager** sits in the Run toolbar group alongside Docker Build. Inspect local TCP and UDP sockets on Linux, filter by project directory and copy a port. It uses `ss` from `iproute2`; it does not stop processes.
- **Build Monitor** adds a bottom tool window with a live timer, warnings, errors and the longest completed stage. It retains 100 summaries per project and charts up to 40 runs. Only IDE Build View events are counted, not shell commands.

## Desktop and browser

- **System and Notification Center** share swipe-to-dismiss, a per-card **×** and **Clear all**. Drag horizontally or use a two-finger swipe. Short gestures snap back. Clear all includes recent entries beyond the visible list, but not later arrivals. Recent entries are hidden in Let, not erased from Mako history.
- **Waybar** now highlights nested controls on hover. Key Stats loses its idle fill, App Activity gets a pulse icon, and the VPN and headset controls distinguish connection state from hover. G435 status uses the last available idle reading.
- **Mini-apps** drop the redundant title and emblem. The full-size close button stays at the upper right. Click animations now vary by control: the clock cycles digits, the bell swings and the power button rebounds in 230 ms.
- **Zen** updates the ChatGPT sidebar, active conversation, header and area below the composer. Code highlighting is preserved. The Firefox theme is unchanged.

## Upgrading to v3.1.0

- **Desktop:** after publication, open **Super+I → About → Check for updates**. From the v3.1.0 checkout, the alternative is `python3 dots/hyprland/apply-material.py --check` followed by `python3 dots/hyprland/apply-material.py`. Review local changes first. Keep the printed backup path. The updater does not install packages. Optional click effects require `gcc`, `pkgconf`, GTK 3 and JSON-GLib.
- **JetBrains:** download the desired ZIP from the [plugin catalog](https://github.com/ra1zzzengpt/Homelet/tree/v3.1.0/apps/jetbrains) and use **Settings → Plugins → Install Plugin from Disk**. The four plugins above require 2026.2+ (build 262). Port Manager does not depend on Docker Build. Build Monitor needs the IDE Language module.
- **Zen:** close the browser, rerun the [Zen theme installer](https://github.com/ra1zzzengpt/Homelet/tree/v3.1.0/themes/zen) for your profile and restart Zen. Use ChatGPT’s dark appearance. Desktop updates do not change browser profiles.

**Full changelog:** https://github.com/ra1zzzengpt/Homelet/compare/v3.0...v3.1.0

<a id="v30"></a>
# Let v3.0 · Capture, focus and developer tools

- **Desktop:** Notification Center, Focus sessions and Let Clips joined Waybar. Record the focused display with **Super+Shift+R**, edit a clip and export MP4 or GIF. Settings added 29 shortcut presets. Wireless batteries added BlueZ, kernel and optional idle Logitech G435 readings.
- **JetBrains:** the collection grew to ten plugins. Project Map introduced the spiral view. Code Replay gained Git history, project and selection videos. Code Poster, Screenshot, Commit Cards and Project Tree added export tools; Icons and File Size extended the Project view.
- **Browsers and themes:** Let YouTube and Let Startpage arrived as experimental Firefox extensions. Discord and Spotify joined the monochrome collection.
- **Repository:** Android, Wear OS, server and IDE projects moved into platform directories under `apps/`. See the [directory guide](docs/REPOSITORY.md) for updated paths.

**Full changelog:** https://github.com/ra1zzzengpt/Homelet/compare/v2.0...v3.0

# Let v2.0 · From the panel to the wrist

Press **Super + Shift + S** to annotate a screenshot, click Ethernet to watch connections cross the map, or open a full week of activity from Waybar. Let v2.0 also brings five widgets to the desktop and lock screen, new tools in Settings, and a redesigned Wear OS face.

## Waybar

- **Key Stats** adds a daily keyboard counter next to App Activity. Hover for the last minute or click for a centered dashboard with hourly totals, your best day, peak hour and current streak. The launcher opens the same panel. Counting is shared across displays, pauses on lock and stops when the module is removed from all outputs. History contains counts by hour, not key identities, text or sequences. Pause and clear are built in.
- **App Activity** replaces the small popup with a centered, monitor-aware view. Filter by application and use a 7 × 24 heatmap, calendar, bars or line chart. Year joins day, week and month. Select a day to inspect its hours. Installed app names and icons replace raw IDs where available, including on the larger desktop widget. Existing history is reused.
- **Ethernet Map** replaces the wired device list with a dotted world map, live transfer rates and country totals. Bright paths show recent TCP activity; dim paths show established connections. Local IPv4/IPv6 lookups include supported WireGuard and TUN traffic. No packet capture, remote IP lookup or address history. Countries are estimates, not physical routes.
- **LARP** animates up to 36 simulated destinations on land without generating network traffic. A separate labeled illustration covers traffic with no visible TCP destinations. Wi-Fi still has its own controls; the default route helps choose the initial view when both links are connected.
- **Weather** now shows a two-column forecast with a large temperature, feels-like reading, daily range and hourly icons. Waybar adds five forecast slots, wind, humidity and precipitation probability. Desktop and lock-screen widgets use four slots. Weather retries after an offline start, and reinstalling keeps the saved location and Waybar visibility setting.

## Screenshot Studio

- **Super + Shift + S** opens a region selector and the new GTK editor. Draw with a pen or marker, add arrows, rectangles, ovals and text, or crop the result. Adjust ink, stroke size and filter strength.
- Blur or pixelate details, or use **Cover** to hide sensitive information with an opaque fill. **Frame** adds rounded corners, a shadow and a gradient from your current palette.
- Undo and redo edits, copy to the clipboard or save a PNG. Existing Print shortcuts remain available.

## Desktop, login and lock screen

- **Network Graph** mirrors download and upload over 40 samples. **System Uptime** shows elapsed time and boot time on a 24-tick dial. **Analog Clock** has a scalloped face and layered hands.
- **GPU Temperature** reads supported `hwmon` or NVIDIA sensors. **Music Player** uses MPRIS metadata, scalloped local artwork and a wavy progress indicator without fetching remote covers. All five widgets work on the desktop and lock screen.
- **Video wallpapers** loop muted local MP4, WebM, MOV or MKV files across displays. The last still image remains the lock-screen background and fallback if the video is unavailable.
- **SDDM** now matches Hyprlock's shape-to-dot password feedback. The animation uses password length only. The theme installer includes the new QML component.

## Let Settings

- **Backups** creates and verifies local ZIP archives of selected preferences, layouts, colors and the still wallpaper. Archives exclude service credentials, activity databases and videos. Keep them private: they are not encrypted and can include custom commands and weather coordinates.
- **Update** checks Pacman and AUR packages independently. Refresh each list or filter by package and version. The page does not install packages.
- **About → Changelog** now browses GitHub releases and commits. Search loaded entries by version, date or text and load older pages without leaving Settings.

## Wear OS · Let Bubble Arcs 1.5

- Pixel 1.3 introduced the larger digits and four curved complications. The design moved to the standalone **Bubble Arcs** package with four arcs, two side slots and outlined complications in always-on mode.
- Version 1.4 separated tangent labels from the thin tracks. Version 1.5 fixes text and icon clipping by respecting Wear OS outer arc bounds. Layout checks cover all 1,440 minutes.
- Bubble Arcs is now the only maintained watchface target. Legacy Stretch, Pixel and Bubble builds and APKs were retired. Bubble Arcs 1.5 updates 1.3 and 1.4 in place; older watchface families need a separate install. The desktop and watchface have independent version numbers.

## Upgrading from v1.0

Use **Settings → About** after the GitHub release is published, or run the following from the v2.0 checkout as your normal user. Review the first command's output before applying. The updater creates a backup and checks for local edits.

```sh
python3 dots/hyprland/apply-material.py --check
python3 dots/hyprland/apply-material.py
```

- The quick installer now includes `python-pillow`, `ffmpeg` and `pacman-contrib`. Installer verification skips the Key Stats timer, even when launched from a running Hyprland session. The desktop updater does not install packages. Add missing dependencies for Screenshot Studio, video playback and Pacman checks respectively.
- Video backgrounds also require `mpvpaper`. AUR checks use `paru` or `yay`. Key Stats needs the Hyprland Lua keyboard event and lock-state query; it was tested on Hyprland 0.57.2.
- For a manual SDDM theme update, run `sudo bash dots/hyprland/install-sddm.sh`. The theme takes effect at the next login.

**Thanks to [Serpantinum](https://github.com/ilyamiro/serpantinum)** for the weather and activity design inspiration. IP geolocation by [DB-IP](https://db-ip.com/) (CC BY 4.0); cartography from [Natural Earth](https://www.naturalearthdata.com/).

**Full changelog:** https://github.com/ra1zzzengpt/Homelet/compare/v1.0...v2.0
