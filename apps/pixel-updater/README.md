# Let Pixel Updater

[![Let Pixel Updater — 3D Google Pixel 10 Pro on the left and LetWidgets / Let Island update controls on the right](../../docs/assets/let-pixel-updater.webp)](../../docs/assets/let-pixel-updater.webp)

An **App Activity**-styled desktop companion for fast wired updates of Homelet Android apps (**LetWidgets**, **Let Island**, and any custom `.apk`) on **Google Pixel 10 Pro** over USB-C.

## Features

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
```
