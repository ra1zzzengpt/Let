---
description: Detailed architecture, UI contracts, worker/threading rules, and testing guidelines for the Hyprland desktop, Waybar, Let Settings, widgets, and lock screen.
---

# AGENTS.md — `dots/hyprland` Desktop & Material Layer

Scoped rules for `dots/hyprland/`. Complements the root [`AGENTS.md`](../../AGENTS.md). Do not confuse desktop widgets with Waybar popups or the Wear OS watch face.

## 1. Key Files

| File | Responsibility |
| --- | --- |
| `config/hypr/material/widgets.py` | GTK widget renderer, monitor chooser, overlay editor, drawing, animation lifecycle |
| `config/hypr/material/widget_layout.py` | `SPECS` / `LOCK_SPECS` / `ALL_SPECS`, normalization, uniform scale, atomic state I/O |
| `config/hypr/material/widget_metrics.py` | Worker-thread CPU, GPU (DRM fdinfo), RAM, disk, and battery metrics |
| `config/hypr/material/widget_audio.py` | Demand-driven CAVA lifecycle reading system audio output monitor |
| `config/hypr/material/widget_feeds.py` | Shared demand-driven GitHub, server, network, uptime, and app-activity feeds |
| `config/hypr/material/settings.py` | Standalone Let Settings GTK Application window (`local.homelet.Settings`) |
| `config/hypr/material/settings_search.py` | Single ordered registry `GROUPS` + `GROUP_META` for accordion sidebar and EN/RU search |
| `config/hypr/material/settings_backend.py` | Narrow config edits, Waybar backups, validated display scale overrides |
| `config/hypr/material/system_settings.py` | Session options (`system.lua`, `hypridle.conf` lock timeout) with rollback |
| `config/hypr/material/keybinds.py` | Custom bindings & stock overrides (`keybinds.json` → `keybinds.lua`) with reload rollback |
| `config/hypr/material/panel_editor.py` | In-memory drag-and-drop Waybar top-level module layout editor |
| `config/hypr/material/wallpaper_library.py` | `source.png` → `current.png` transform pipeline (`original`, `mono`, `theme`) + video wallpapers |
| `config/hypr/material/lock_layout.py` & `lock_session.py` & `lock_widgets.py` | Hyprlock widget prep, supervisor, and headless PNG worker |
| `config/waybar/palettes.py` | 12 shell color palettes (`PALETTES`) and palette switching |
| `config/waybar/popups.py` & `popup_position.py` | Shared GTK layer-shell popups and multi-output transient placement |
| `config/waybar/system_panel.py` & `quick_settings.py` & `notification_history.py` | Right-anchored system drawer, quick controls, and Mako history normalization |
| `config/waybar/typing_sound.py` & `button_wave.py` | Dynamic GTK sound attachment, presets/custom WAV, and outline ripple effect |
| `config/waybar/app_activity.py` & `activity_popup.py` & `activity_chart.py` | Foreground app-class duration tracking, reader icon lookup, shared hourly chart |
| `material-update.json` & `apply-material.py` | Shipped file manifest, `LEGACY` SHA-256 allowlist, safe backup/apply/restore |

## 2. Desktop & Lock-Screen Widgets

### Surfaces & Editor Contract
- **Desktop widgets** are transparent GTK layer-shell surfaces on layer **BOTTOM** (above wallpaper, below windows) with an **empty input region** (click-through).
- **Editor** (`widgets.py edit` / `widgets.py lock-edit`) is an **OVERLAY** surface with keyboard focus on the chosen monitor. Edits live in memory until **Save**; **Cancel / Esc** discards; **Remove / Delete** removes selection.
- **No solid card backgrounds** on widgets: draw only indicators, contours, icons, and soft text outlines for readability over arbitrary wallpapers. Selection frames and scale handles appear only in the editor.
- Always derive colors from `self.app.colors` matching `palettes.PALETTES` (`[name, surface, raised, accent, text, muted]`).

### Geometry, Rotation & Scaling
- Preserve existing widget type keys and stable instance IDs.
- Use `layouts.fit(item, screen)` and `layouts.resize(item, screen, dx, dy)` with **uniform scale** (`MIN_SCALE=0.7`, `MAX_SCALE=2.0`); screen bounds always take precedence.
- Proportions come from `SPECS` / `ALL_SPECS`, never from saved normalized `w/h`.
- Never use initial GTK window dimensions before Wayland configure (can be 200×200); use `Surface.size()` from monitor geometry.
- State (`$XDG_STATE_HOME/homelet/widgets.json`) stores normalized `x`, `y`, `w`, `h`, `rotation` (0–360°, desktop only), per-instance `animated`, and `id`. `save_monitor` writes atomically and preserves layouts of disconnected monitors. Match layouts by **connector name** before coordinates so fractional scale or output re-enumeration does not swap monitors.

### Adding a New Widget Type
1. Register a stable key in `widget_layout.SPECS`: `(title, base_width, base_height)` in logical pixels. The Add picker and Settings gallery populate automatically.
2. For standard metrics, add to `widget_metrics.KINDS` and implement `<kind>_sample()` returning `record(value, detail, fraction)` (`fraction` in `0..1` or `None`; never fabricate zero for missing data — display `—`, `Unavailable`, or `No battery`).
3. For custom visuals, add `draw_<name>` on `Surface` and dispatch in `Surface.draw` using base `SPECS` dimensions (Cairo uniform scaling is applied by caller).
4. Wire demand-driven data in `Widgets.sync_data` and cleanup in `shutdown`. Run all blocking I/O, network, and subprocesses off the GTK main thread; return results via `GLib.idle_add`.
5. Keep preview contexts free of network requests (render an explicit waiting state when feeds are absent).

### Live Shapes, Contours & Animation
- `STATIC_KINDS` and `LIVE_KINDS` share `Surface.draw_live` and normalized Material cubic contours from `pixel_shapes.json` (preserve `SHAPES-SOURCES.txt` & `SHAPES-LICENSE.txt`). Only `LIVE_KINDS` or active `metric_fraction` transitions (0.8s interpolation) run the single shared ~30 fps `animation_timer` managed by `ensure_animation`.
- Never create per-widget timers. Stop the timer when the last live shape is removed and on `shutdown`.
- `animate` invalidates only affected widget regions.

### Metrics, Audio & Feeds Performance
- Collect data **only** when that widget kind exists on a connected output or in the editor. Never spawn duplicate collectors per widget instance.
- Cadences: system metrics ~5s, weather ~10m, clock on minute boundary.
- **GPU DRM fdinfo:** Distinguish device-wide utilization from accessible user DRM clients; deduplicate by `(drm-pdev, drm-client-id)`, compute counter deltas, account for engine capacity (ref: `https://docs.kernel.org/gpu/drm-usage-stats.html`).
- **Audio:** CAVA starts only when an equalizer is present, uses the **output monitor** only (never microphone), and stops immediately when removed. In tests, use a temporary silent PulseAudio null sink and remove it afterward.
- **Information feeds (`widget_feeds.py`):** `Feeds.sync` starts at most one worker per requested family; `stop()` ignores late results. `github_activity` (560×460) runs its `commits` feed (`github_commits.load`, 10m cache with stale fallback) independently of the contribution calendar.

## 3. Lock Screen & Native Hyprlock Patch

- `widgets.py lock-edit` edits `lock-widgets.json` via `lock_layout.save` (never desktop `widgets.json`). `ensure_password` guarantees exactly one `password` field per monitor; password previews never accept input.
- `Surface.draw_item` renders both editor previews and lock PNGs. Multiply sizes/positions by fractional monitor scale; convert Cairo top-origin Y to Hyprlock bottom-origin (negative Y offset for top alignment). Native password/label widgets stay above images in `zindex`.
- `lock_session.py` launches Hyprlock immediately, then starts headless `lock_widgets.py` (no windows, never touches PAM, stops when supervisor exits; worker crash must never unlock session). Never replace session-lock with a GTK overlay.
- `tools/material-lock.patch` modifies only image reload (`reload_time_ms` >= 50 ms), `general:transition_color`, and per-position password shape-to-dot birth timestamps (settling in 420 ms, marked by `✦` format, never retaining characters). Generated stock fallback must strip custom keys and `✦`.
- Marker `lock-widgets-v1` is written beside the local binary only after building the patched build. Validate native lock configs and typing only inside a nested compositor with synthetic input, never submitting real auth.

## 4. Let Settings (`settings.py`, `settings_search.py`, `settings.css`)

- Standalone GTK `ApplicationWindow` (`local.homelet.Settings`), **not** a layer-shell popup. `--install-launcher` runs headless to write user desktop entries.
- **Accordion sidebar & search:** `settings_search.GROUPS` and `GROUP_META` are the single source of truth for the collapsible category sidebar (`Desktop`, `System`, `Input`, `Services`, `About`) and bilingual EN/RU search. Navigating via `show_page` or search auto-expands the target group (`set_group_expanded(..., exclusive=True)`) and updates `.expanded` / `.has-active` / `.selected` classes. Chevron rotation and `Gtk.Revealer` transitions must respect `animations_enabled()`.
- **Worker pattern:** Run blocking actions via `Settings.work`. Read all GTK control values **before** starting the worker thread; never touch GTK widgets from workers.
- **Keybinds (`keybinds.py`):** Writes `~/.local/state/homelet/keybinds.json` and generates `keybinds.lua` loaded by `material/bindings.lua`. Stock overrides emit `hl.unbind` before `hl.bind`; disabled entries emit only `hl.unbind`. Always run `hyprctl reload`, check `configerrors`, and roll back on rejection.
- **System settings (`system_settings.py`):** Renders touchpad/motion to `~/.local/state/homelet/system.lua` (loaded last by `settings.lua`). Lock timeout edits only the `hypridle.conf` listener with `on-timeout = loginctl lock-session`. Roll back all touched files on reload failure.
- **Display scale (`display_settings.lua`):** Loaded before monitor/host rules; overlays saved scales via `homelet_set_scale` (`hyprctl eval`). Validate monitor names and finite scale bounds; never rewrite `host.lua` or build shell strings from monitor names.
- **Wallpapers (`wallpaper_library.py`):** Keep unmodified `source.png` and derived `current.png` serialized by file lock + atomic replace. Never stack filters onto an already filtered `current.png`. Palette changes trigger `palettes.apply` off the GTK thread.
- **Panel editor (`panel_editor.py`):** Keep drag-and-drop drafts in memory; Preview and Cancel never write config. Save checks for concurrent edits, writes only the three top-level Waybar module lists (preserving nested groups & module definitions), backs up, and rolls back on reload error.

## 5. Waybar, Popups, Drawer & Hardware Panels

- **Multi-output placement (`waybar/popup_position.py`):** Capture pointer output (focused output in gaps), resolve GDK monitor by connector before coordinates, close bound menus on monitor removal. Same-output invocation toggles; another-output invocation recreates there. Update GTK placement on popup size change.
- **System drawer (`system_panel.py`, `quick_settings.py`):** Right-anchored `homelet-system-panel` opened from Waybar power button (`custom/settings` is a separate Waybar button). Poll Mako active/history and devices in workers **only while open**; flush pending slider writes on close; never persist notification bodies; scope hidden history IDs to D-Bus session + Mako owner; keep top-right close button separate from card actions; power actions require confirmation.
- **Widget feedback (`typing_sound.py`, `button_wave.py`):** `attach_window` hooks dynamically created controls. Outline pulse follows the **Animations** switch, not the sound switch. `button_sample` selects a fixed preset or private `button-custom.wav` in state (never a shell command). Keep both Serpantinum WAVs with notices/license.
- **Clipboard (`hypr/clipboard.sh`, `clipboard_popup.py`, `clipboard_history.py`):** Independent locked text/image `wl-paste` watchers over Cliphist DB. Pins are private content-addressed files. Previews/actions run in workers and drop late results after filter/close.
- **Network (`connections.py`, `wifi_status.py`, `wifi_popup.py`, `network_flows.py`, `network_map.py`):** Query `nmcli` in workers only while open; pass Wi-Fi passwords on `stdin` (never argv/files/logs) and strip raw output from errors. Ethernet map uses offline DB-IP/Natural Earth atlas (`tools/network_atlas.py`), never logs endpoints, and labels simulated LARP paths clearly.
- **Bluetooth (`bluetooth_status.py`, `bluetooth_agent.py`):** Read BlueZ ObjectManager + optional `pactl` in workers. Register an application-scoped `KeyboardDisplay` agent (never default); accept pairing only from BlueZ owner for the selected device with explicit user click; reject pending & unregister on close; release only this app's discovery lease.
- **Audio mixer (`audio_mixer.py`, `audio_popup.py`):** Query `pactl` JSON, coalesce slider writes per target off GTK, keep controls alive during polls so drags aren't interrupted, flush final value on close via app hold/release.
- **Battery (`battery_status.py`):** Prefer UPower display/physical battery time estimates; derive energy/rate only in charging/discharging states with valid readings; never mix missing capacities into multi-battery health; revalidate `ActiveProfile` availability across modern/legacy power-profiles services.
- **Activity & GitHub dashboards (`app_activity.py`, `activity_apps.py`, `activity_chart.py`, `github_dashboard.py`):** Aggregate foreground durations from `workspaces.py` (never per output/frame). Start tracking at login by default without overriding explicit pause. Never store window titles or input. Resolve app names/icons in the reader (GTK icons on main thread). `github_dashboard.py` fetches optional tabs only on selection and drops late GTK callbacks on close.
- **Waybar CFFI motion (`tools/waybar_motion.c` / `waybar_motion.py`):** Never commit compiled `.so` files. Test via `tests/check_waybar_motion.c` compiled with `pkg-config --cflags --libs gtk+-3.0 json-glib-1.0` and `-lm` under isolated `XDG_STATE_HOME`. Preserve native click handlers and restore GTK rendering after each short animation.

## 6. Verification Checklist (`dots/hyprland`)

```sh
python3 dots/hyprland/tests/test_widgets.py
python3 dots/hyprland/tests/test_widget_metrics.py
python3 dots/hyprland/tests/test_widget_animation.py
python3 dots/hyprland/tests/test_lock_layout.py
python3 dots/hyprland/tests/test_settings.py
python3 -m unittest dots/hyprland/tests/test_settings_search.py dots/hyprland/tests/test_settings_motion.py dots/hyprland/tests/test_system_overview.py
python3 dots/hyprland/tests/test_material.py
python3 dots/hyprland/tests/test_dots_update.py
python3 dots/hyprland/tests/test_notification_history.py
python3 dots/hyprland/tests/test_quick_settings.py
python3 dots/hyprland/tests/test_popups.py
python3 dots/hyprland/tests/test_wireless.py
python3 dots/hyprland/apply-material.py --check
```

Keep Font SIL OFL (`config/hypr/material/FONT-LICENSE.txt`) intact whenever touching Bubble font assets.
