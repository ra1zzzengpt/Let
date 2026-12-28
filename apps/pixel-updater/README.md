# Let Pixel Updater

[![Let Pixel Updater — 3D Google Pixel 10 Pro on the left and LetWidgets / Let Island update controls on the right](../../docs/assets/let-pixel-updater.webp)](../../docs/assets/let-pixel-updater.webp)

A **Let** desktop companion for fast wired updates of Homelet Android apps (**LetWidgets**, **Let Island**, and any custom `.apk`) on **Google Pixel 10 Pro** over USB-C.

## Features

On Hyprland with `gtk-layer-shell`, the updater slides into the center of the pointer's display
like **App Activity**, without tiling or resizing other windows. Press **Esc**, use **×**, or run
the launcher again to dismiss it when idle. On other displays it falls back to a compact dialog.

The shared [device studio](../pixel_studio/) shows the model specifications before connection. Once authorized,
the charge dial and system strip show the battery, Android version, API level, security patch and device codename
reported by ADB. Missing values appear as dashes. On systems without OpenGL 3.3, the card uses a static
render of the same model; ADB updates and device readings still work. The screenshot above uses demo data.

- **Interactive 3D Google Pixel 10 Pro model** on the left (OpenGL 3.3 SDF, real `152.8 × 72.0 × 8.5 mm` proportions, asymmetric camera bar with 5× periscope, flash and IR temperature sensor, studio HDRI lighting, soft shadows, SIM tray, and USB-C port with pins):
  - mouse drag rotation (fast 60 fps interactive pass while moving), automatic 4× SSAA refinement once settled, and quick camera presets (`Back`, `Screen`, `Cameras`, `USB-C`);
  - multi-level caching (`~/.cache/homelet/pixel-updater/`): disk cache for compiled shader binaries and rendered 4× SSAA frames plus a GPU texture LRU cache for instant startup and zero idle load;
  - 5 body finishes: `Obsidian`, `Porcelain`, `Jade`, `Moonstone`, and `Theme`;
  - live OLED display reflecting connection status, on-phone authorization prompts, and install progress.
- **Fast wired USB updates (`adb`)** on the right:
  - auto-discovers `LetWidgets` and `Let Island` in the repository and compares installed versions on Pixel against local APKs and source trees;
  - one-click install/update (`Update`, `Update all`) or full local build + install (`Build & update`);
  - checks and opens required Android permission screens directly on Pixel (`Overlay`, `Media access`, `Notifications`, `Do Not Disturb`, `App info`);
  - safe signature-mismatch handling with explicit reinstall confirmation;
  - **Custom APK** tab with SDK-free `AndroidManifest.xml` inspection and drag-and-drop.

## Usage

Requires Python 3.10+, GTK 3 (`python-gobject`), OpenGL (`libGL.so.1`), and `adb` (`android-tools`):

```sh
python3 apps/pixel-updater/pixel_updater.py
```

Add an application menu launcher (`~/.local/share/applications/`):

```sh
python3 apps/pixel-updater/pixel_updater.py --install-launcher
```

## Tests

```sh
python3 -m unittest discover -s apps/pixel-updater/tests
python3 apps/pixel_studio/test_studio.py  # GTK display required
```
