# Let Pixel Watch Updater

[![Let Pixel Watch Updater — charge dial and Wear OS updates with demo data](../../docs/assets/let-pixel-watch-updater.webp)](../../docs/assets/let-pixel-watch-updater.webp)

A **Let** desktop companion for fast Wear OS updates of Homelet watchfaces (**Let Bubble Arcs**) and any custom Wear OS `.apk` on **Google Pixel Watch 4** over Wireless Debugging (Wi-Fi ADB).

## Features

On Hyprland with `gtk-layer-shell`, the updater slides into the center of the pointer's display
like **App Activity**, without tiling or resizing other windows. Press **Esc**, use **×**, or run
the launcher again to dismiss it when idle. On other displays it falls back to a compact dialog.

The shared [device studio](../pixel_studio/) shows the model specifications before connection. Once authorized,
the charge dial and system strip show the battery, Android version, API level, security patch and device codename
reported by ADB. Missing values appear as dashes. On systems without OpenGL 3.3, the card uses a static
render of the same model; ADB updates and device readings still work. The screenshot above uses demo data.

- **Interactive 3D Google Pixel Watch 4 model** on the left (OpenGL 3.3 SDF, `45 mm` Actua 360 domed 3D glass, recycled aluminum pebble case, knurled haptic crown, recessed side button, Pixel Watch 4 dual side Quick Charge pins, rear multi-path optical HR/SpO2/cEDA sensor dome, and integrated Active Band):
  - mouse drag rotation (fast 60 fps interactive pass while moving), automatic 4× SSAA studio refinement once settled, and quick camera presets (`Front`, `Crown`, `Back`, `Pins`);
  - multi-level caching (`~/.cache/homelet/pixel-watch-updater/`): disk cache for compiled shader binaries and rendered 4× SSAA frames plus a GPU texture LRU cache for instant startup and zero idle load;
  - 5 finishes: `Obsidian`, `Porcelain`, `Moonstone`, `Iris`, and `Theme`;
  - live round Actua 360 OLED display rendering **Let Bubble Arcs** in AOD/active states, pairing prompts, and circular install progress.
- **Wireless ADB (`adb pair` / `adb connect` / mDNS) & watchface updates** on the right:
  - auto-discovers **Let Bubble Arcs** (`dev.homelet.watchface.arcs`) in `apps/wear-os/watchfaces/` and compares the installed version on your watch against the local APK and source tree;
  - one-click Wi-Fi mDNS discovery (`adb mdns services`), built-in first-time pairing (passes the 6-digit code over `stdin`, never `argv`), and saved last endpoint for fast reconnects;
  - ignores USB-connected Pixel phones so you never install a Wear OS watchface onto your phone by mistake;
  - **Custom APK** tab with SDK-free `AndroidManifest.xml` inspection, Watch Face / Wear App detection, and drag-and-drop.

## Usage

Requires Python 3.10+, GTK 3 (`python-gobject`), OpenGL (`libGL.so.1`), and `adb` (`android-tools`):

```sh
python3 apps/pixel-watch-updater/pixel_watch_updater.py
```

Add an application menu launcher (`~/.local/share/applications/`):

```sh
python3 apps/pixel-watch-updater/pixel_watch_updater.py --install-launcher
```

## Tests

```sh
python3 -m unittest discover -s apps/pixel-watch-updater/tests
python3 apps/pixel_studio/test_studio.py  # GTK display required
```
