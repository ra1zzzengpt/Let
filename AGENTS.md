---
description: Core repository memory, invariants, safety rules, and verification commands for the Homelet (Let) monorepo.
---

# AGENTS.md — Homelet (Let) Repository Guide

User requests take priority over this document. Always inspect the current implementation before editing; code evolves faster than docs.

For deep Hyprland, Waybar, Let Settings, desktop/lock-screen widgets, popups, and Material layer rules, read [`dots/hyprland/AGENTS.md`](dots/hyprland/AGENTS.md) (loaded automatically when operating inside `dots/hyprland/`).

## 1. Repository Map

| Path | Scope | Notes |
| --- | --- | --- |
| `dots/hyprland/` | Arch Linux + Hyprland (Lua), Waybar, Kitty, Fuzzel, Mako, SDDM, Let Settings, Widgets, Screenshot Studio, Let Clips | See [`dots/hyprland/AGENTS.md`](dots/hyprland/AGENTS.md) |
| `apps/jetbrains/` | 13 independent IntelliJ Platform plugins (`build.py` for 11 Let plugins on 2026.2+; Gradle for `docker-build` & `license-header` on 2025.3+) | Prebuilt ZIPs + `SHA256SUMS` live in each plugin's `dist/` |
| `apps/android/letwidgets/` | LetWidgets 4.8 Android app (8 widgets, 10 shapes, no Gradle / no 3rd-party libs) | Package `local.monochrome.devwidgets`; prebuilt APK + `SHA256SUMS` in `dist/` |
| `apps/wear-os/watchfaces/` | Let Bubble Arcs 1.5 (Wear OS 4+) | Sole maintained watchface target |
| `apps/firefox/` | `startpage` & `youtube` WebExtensions (Firefox 140+) | Built via `apps/firefox/build.py`; smoke test in `apps/firefox/tests/smoke.py` |
| `apps/server/agent/` | Read-only Python stdlib + Docker host/container telemetry agent | `GET`-only API; unit tests in `apps/server/agent/tests/` |
| `themes/` | 7 monochrome themes (`clion`, `rustrover`, `zen`, `firefox`, `telegram`, `discord`, `spotify`) | Sources in `src/` or `chrome/`; built artifacts in `dist/` |
| `installers/let/` | Interactive installer wizard, declarative JSON plans, backup & rollback (`--restore`) | Entry points: `install.sh`, `let.py`, legacy `homelet.py` |
| `scripts/` | `check.py` (repo integrity) & `build-themes.py` | Run before finishing any change |
| `docs/` | `INSTALL.md`, `DEVELOPMENT.md`, `REPOSITORY.md`, `RELEASING.md`, `assets/` | Relative Markdown links are checked by `scripts/check.py` |

## 2. Core Invariants & Compatibility

- **Branding vs. stable internals:** Public UI, banners, and docs use **Let**. Keep technical paths (`~/.local/state/homelet`, `~/.local/share/homelet`), GTK application IDs (`local.homelet.*`), env vars (`HOMELET_*`), Android package ID (`local.monochrome.devwidgets`), signing key aliases, and `.github/workflows/devwidgets-release.yml` stable so existing installations upgrade in place.
- **Git hygiene (never commit):** Signing keys (`signing/`, `*.p12`, `*.jks`, `*.keystore`, `*.idsig`), Android SDKs (`.toolchain/`), `build/`, `__pycache__/`, compiled native `.so` libraries, `.local/`, personal configs/tokens (`ssh.json`, `agent.token`, `host.lua`), wallpaper sources/favorites, or user activity/clipboard databases. Sample configs must use `.example.json` / `.example.lua` with synthetic data.
- **Distributables in Git:** Prebuilt `dist/` artifacts for themes, JetBrains plugins, Firefox add-ons, Android APKs, and Wear OS APKs are intentionally tracked so users can install straight from checkout. Whenever you modify source files of a theme or plugin, rebuild its `dist/` and refresh `SHA256SUMS` where applicable.
- **Third-party attribution:** Preserve bundled licenses and source notices (`FONT-LICENSE.txt`, `SHAPES-LICENSE.txt`, `SHAPES-SOURCES.txt`, `SERPANTINUM-LICENSE.md`, `SERPANTINUM-SOURCES.txt`, `NETWORK-SOURCES.txt`, `WORKSPACE-TURN-LICENSE.txt`, `THIRD_PARTY_NOTICES.md`).
- **Documentation & README:** Root `README.md` is the English project overview (keep component links and Wear Installer 2 instructions intact). Every relative Markdown link in the repo must point to an existing file (`scripts/check.py` enforces this).

## 3. Safety & Test Isolation Rules

Never mutate or disrupt the developer's live session during development or verification:

- **No live hardware/session mutations:** Never toggle the user's Wi-Fi, VPN, Bluetooth devices/pairing/audio profiles, real default audio sink, power profiles, monitor scales, or lock/unlock the real user session. Use mocks, isolated D-Bus/PulseAudio null sinks (cleaned up after test), temporary `XDG_STATE_HOME` / `XDG_CONFIG_HOME`, or a nested Hyprland instance.
- **No user data leaks:** Never read, log, or print real clipboard contents, window titles, socket endpoints, password characters, or foreign process argv/env.
- **Safe subprocesses:** Always pass argument lists (never shell string interpolation with untrusted names/paths), set timeouts, never pass secrets via `argv`, and never invoke `sudo` from desktop widgets or background helpers.
- **Android signing & Git tags:** Pushing **any** Git tag triggers `devwidgets-release.yml` and publishes a real GitHub Release. Never push test tags, and never overwrite or replace existing Android release keys.

## 4. Verification Commands

Run from the repository root (`Python 3.10+`; `JDK 17+` for LetWidgets; `JDK 21+` for JetBrains plugins):

```sh
# Repository-wide integrity (syntax, JSON/XML, shell, MD links, ZIP/APK checksums)
python3 scripts/check.py
git diff --check

# Themes (rebuilds all 7 themes into dist/)
python3 scripts/build-themes.py

# Installer, Server Agent, Android, Firefox
python3 installers/let/tests/test_installer.py
python3 -m unittest discover -s apps/server/agent/tests
python3 apps/android/letwidgets/tests/run.py
python3 apps/android/letwidgets/tests/release_test.py
python3 apps/firefox/tests/smoke.py

# Hyprland desktop & updater checks (see dots/hyprland/AGENTS.md for full list)
python3 dots/hyprland/tests/test_material.py
python3 dots/hyprland/tests/test_settings.py
python3 -m unittest dots/hyprland/tests/test_settings_search.py dots/hyprland/tests/test_settings_motion.py
python3 dots/hyprland/tests/test_widgets.py
python3 dots/hyprland/tests/test_widget_metrics.py
python3 dots/hyprland/apply-material.py --check
```

JetBrains plugins (offline):
```sh
IDE_HOME=/path/to/CLion python3 apps/jetbrains/build.py
# Or Gradle for docker-build / license-header:
# JAVA_HOME=/usr/lib/jvm/java-21-openjdk ./gradlew build buildPlugin
```

## 5. Desktop Updater & Config Sync (`dots/hyprland`)

- Any new shipped file under `dots/hyprland/config/` must be registered in `dots/hyprland/material-update.json` (with value `null`) and any new Arch package dependency declared in `installers/let/core.py`.
- When modifying an existing tracked file under `dots/hyprland/config/`, record its **pre-edit SHA-256 hash** in `LEGACY` inside `dots/hyprland/apply-material.py` so existing users can upgrade cleanly without false local-edit conflicts.
- Never replace `~/.config/hypr` or `~/.config/waybar` wholesale; they may be symlinks containing personal bindings, monitor scale, weather location, and tokens.
- Only run `python3 dots/hyprland/apply-material.py && hyprctl configerrors` when the user explicitly asks to apply changes to the running desktop (and never mid-edit while a widget editor has unsaved changes).

## 6. Commit Conventions

`Co-authored-by` trailers are optional. Include only entries corresponding to actual participants in the commit; omit if none apply:

```text
Co-authored-by: Claude <noreply@anthropic.com>
Co-authored-by: Codex <codex@openai.com>
Co-authored-by: chatgpt-codex-connector[bot] <199175422+chatgpt-codex-connector[bot]@users.noreply.github.com>
Co-authored-by: opencode-agent[bot] <opencode-agent[bot]@users.noreply.github.com>
Co-authored-by: OpenCode <66570915+anomalyco@users.noreply.github.com>
Co-authored-by: Cursor <cursoragent@cursor.com>
Co-authored-by: Copilot <copilot@github.com>
Co-authored-by: GitHub Copilot <noreply@github.com>
Co-authored-by: gemini-code-assist[bot] <176961590+gemini-code-assist[bot]@users.noreply.github.com>
Co-authored-by: gemini-cli <218195315+gemini-cli@users.noreply.github.com>
```
