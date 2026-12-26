# LetWidgets

**[LetWidgets 5.0 · Android 8+](dist/LetWidgets-5.0-standalone.apk)** · 14 widgets · [Checksums](dist/SHA256SUMS) · [Source archive](dist/LetWidgets-source.zip)

**Before removing 4.x:** export photos to a ZIP outside the app, note settings and back up anything else you need. The 5.0 APK keeps the main package `local.monochrome.devwidgets` but has a **new signing certificate**. Android requires removing the older main app first. Uninstalling deletes its private data and removes widget placements. Install 5.0, import photos, configure the widgets again and re-add them. The separate 4.9 Preview can stay installed; it does not share data. The [4.8 APK](dist/legacy/LetWidgets-4.8-standalone.apk) is archived, not an upgrade path from 5.0.

![LetWidgets in light and dark modes on an Android 15 test launcher](pixel-widgets.webp)

*Weather: Open-Meteo (CC BY 4.0). Shown in an emulator, not a capture of the Pixel launcher.*

## Pixel-style widgets

Open **Widgets → LetWidgets** in your launcher, or use the Add buttons in the app. These are independent Android widgets, not Google services. They use the system wallpaper palette on Android 12+.

- **Current weather:** a diagonal capsule for temperature and conditions. Resize to a row, column or small temperature circle.
- **Weather forecast:** the compact view shows current conditions. Enlarge for hourly readings and a daily row. Tap for eight hourly readings and a seven-day outlook with precipitation probabilities. Select **Classic monochrome card** to restore the shape picker.
- **At a glance:** transparent date and weather for a chosen city. Tap the date to launch the calendar or the temperature for the forecast. Does not read personal events, flights or messages.
- **Digital clock:** date, 12/24-hour time and the next system alarm when available and space permits. Resize vertically to stack hours and minutes.
- **World clock:** tap to select one to four time zones, each with its own local weekday. Uses the Android time-zone database, not a network service.
- **Stopwatch:** tap the lower button to start, pause or resume, the flag to mark a split, or the circular arrow to reset. Shows the latest cumulative split. Each instance has its own time. Running timers reset at reboot.
- **Battery:** phone charge and charging status, with device name in tall layouts. Tap to open Android power settings. The launcher refreshes periodically (about 30 minutes, subject to Android delays) and on supported power events. No Bluetooth permission or accessory readings.

![Scallop, Numeral, Day and Clover in the mint palette](analog-faces.webp)

## Clocks, shapes and weather

**Stretch clock:** the live time fills the available width and height independently. Font size follows height; horizontal glyph compression follows width via native `TextClock.setTextScaleX`. The bundled **Let Display** font is a renamed Inter Display Light derivative: footless 1, open 4, smaller round colon dots and eight height masters that preserve fine crossbars while extending the stems. The closest master is fitted continuously to the available size. There are no vertical view transforms or date. See [font attribution and license](app/THIRD_PARTY_NOTICES.md). Resize into a narrow tall rectangle for elongated digits. The 12/24-hour preference and time zone follow the phone. Transparent by default; choosing a shape enables a gray background, which can be switched off again.

**Analog clock:** four locally drawn faces inspired by the [Pixel Clock widgets](https://9to5google.com/2021/10/12/material-you-google-clock-widgets/). **Scallop** has a curved weekday and date, short hands and a moving dot. **Numeral** features oversized 12/3/6/9 numerals. **Day** has an outlined hour hand and date at three o’clock. **Clover** has four rounded lobes. Tap a face to restore its original silhouette, or customize the shape below. On an in-place upgrade, Minimal becomes Scallop and Outline becomes Day.

Android 12+ supplies wallpaper colors and light/dark tones. Earlier versions use the mint palette. Native launcher clocks keep time without polling; the seconds hand or dot requires Android 12+ and system support for clock seconds. The date uses the device locale and refreshes with one shared, non-waking alarm; Android may defer it while asleep.

**Tap either clock to open alarms immediately.** Settings remain accessible in **LetWidgets → Widget shapes → Clocks & weather**, or through the launcher's widget edit control. Each installed clock has its own face/shape/background settings.

**Shape selection:** Photos, activity widgets, analog and stretch clocks and classic weather support the existing ten shapes. Photo and activity widget settings are shared by type. The new Pixel-style layouts follow their own geometry.

**Weather:** search and select one or two cities per instance, then **Save & refresh**. Edit later from the weather screen or **Widget shapes**. Weather jobs reuse successful results for the same coordinates across instances in a refresh cycle.

The forecast and capsule use exactly the same invisible touch layout as Photos: **left 25% = previous city, middle 50% = open weather, right 25% = next city**. There are no visible arrows, city counters or button backgrounds. With one city, all three zones open its card; with no cities, all open setup. The zones have accessibility labels. The expanded weather card retains swipe navigation, manual refresh and settings. Android reserves horizontal swipes directly on ordinary home-screen widgets for launcher pages ([Android widget limitations](https://developer.android.com/develop/ui/views/appwidgets/overview#limitations)).

Weather comes from [Open-Meteo](https://open-meteo.com/) current model estimates and daily forecasts (CC BY 4.0), with GeoNames search through Open-Meteo. The service receives search terms and selected coordinates; no GPS permission is requested. Temperatures are Celsius. A network-constrained job requests updates about every 30 minutes; Android may delay it. Manual refresh in the weather card has a 15-second cooldown. Each city keeps its cache and dated timestamp; failed updates preserve existing data, and missing values show a dash. Failed/old data is marked Cached when next rendered. Changing only a shape preserves that city's cached weather.

Validation: signed with SDK/build-tools 36. Tested the new widgets on an Android 15 emulator with a test AppWidgetHost, including light/dark mode, real weather, and stopwatch controls. Actual launcher sizes and system integrations vary.


## Photos

Open **Choose photos & customize** to pick multiple images through Android's document picker. Only selected images are accessed; no broad gallery permission is requested. Copies are stored privately, so deleting or moving a gallery original does not break the widget. Each image may be up to 100 MB. Unsupported or unavailable selections are reported; successfully imported images are retained. GIF/animated images display as stills.

- **Add Photos** pins a resizable widget, starting at 2 × 2 cells. The launcher widget list also works. An empty widget opens photo setup.
- **Rounded, Circle, Capsule, Arch, Pebble, Flower, Soft star, Bloom, Scallop, Clover** shape masks have a live preview and center-crop the widget image. Circular shapes keep their proportions when resized.
- **Black & white widget** applies to the rendered widget only. Originals, exports and the full-screen viewer remain in color.
- Set the interval in minutes: **0** means manual; **15–10080** minutes enables automatic rotation. A 15-minute periodic Android job checks whether a change is due. This is approximate: non-multiple intervals round up to a later job, and Doze/battery saving can delay it further. No exact alarm or battery exemption is requested.
- **Invisible touch zones** cover the full widget height: the left 25% goes to the previous photo, the middle 50% opens the displayed photo, and the right 25% goes to the next photo. No arrows, shadows, button backgrounds or settings icon are drawn. Navigation restarts that widget's interval. All three zones retain accessibility labels and keyboard focus. The in-app widget preview uses the same zones. An empty album opens setup; if a photo cannot be decoded, the center opens album management and the edges still let you skip it. The dedicated full-screen photo viewer retains horizontal swipes and accessible navigation buttons.
- **Import photos from ZIP** appends decoded images to the private album, including images in nested folders and archives exported by this app. Archive names never become output paths: private filenames are generated. Unsupported files and hidden metadata are skipped. The limits are 100 MB per entry, 512 MB total inflated bytes and 1000 entries, measured while reading even ignored entries. CRC/size errors stop the import; already imported valid photos are retained, and the result reports added/skipped counts and any stop reason. Invalid entries leave no partial photo files. Keep the app open during import.
- **Save all originals as ZIP** writes the complete album to a location selected in Android's document picker. Photos retain their original bytes; archive names are generated unique names. A failed export may leave a partial destination file: retry and replace it. The source photos remain intact.
- Album thumbnails let you inspect and remove private copies, with confirmation. Removal never deletes gallery originals. The album is paginated in groups of 20.

All Photos instances share **one album, shape, monochrome setting and interval**, with independent current positions. Local photos never go to GitHub or the configured server. Private copies are removed when the app is uninstalled or its data is cleared; export before doing so. Keep the app open while importing or exporting; interrupted operations may need to be retried.

**Pixel Launcher limitation:** ordinary Android widgets cannot intercept horizontal home-screen swipes; those navigate launcher pages. Home-screen navigation here uses invisible edge tap zones; horizontal swipes work in the photo viewer. See [Android widget gesture restrictions](https://developer.android.com/develop/ui/views/appwidgets/overview#limitations). This app does not replace the launcher or use accessibility overlays.

## Your GitHub and server

Open **GitHub and server settings**, enter your GitHub username, server hostname or IP, and TCP port, then tap **Save and refresh**. These settings apply to all data widgets. IPv4, IPv6 and DNS names are supported. Enter a hostname without `https://`, a path or an embedded port. No account password, GitHub token or SSH key is needed.

Fresh installations start with empty GitHub/server fields and make no data requests until configured. Leave either field blank to disable its check. The contribution grid and profile link use the selected username; the status widget displays the selected endpoint. Tap **Set up GitHub**, an unconfigured small grid or the server address to open settings; settings are also always available from the app.

Changing settings starts a new cache and refreshes the widgets. A request from the previous profile cannot publish its results into the new cache. Upgrades from older APKs with existing data retain the previous author's profile until changed, so installed widgets continue working. Code / Life does not depend on these settings.

## Widgets

Sizes below are **width × height** in launcher cells.

| Widget | Size | Contents |
| --- | --- | --- |
| GitHub + Server | 4 × 2 | 26-week contribution calendar, TCP availability, timestamps and refresh |
| Contributions | 2 × 1 | Dense activity grid: 26 weeks (up to 182 days), 7 days per week |
| Code / Life | 2 × 1 | Notification suppression on/off, without changing audio volumes |
| GitHub streak | 1 × 1 | Consecutive contribution days, with current/cached/unknown states |
| Photos | 2 × 2 and larger | Selected photos, ten shapes, monochrome and invisible edge navigation |
| Pixel analog clock | 2 × 2 and larger | Live Material You faces and ten shape options in Preview |
| Stretch clock | 4 × 2, resizable both ways | Independently stretched live digits, no date, optional shaped background |
| Material weather | 1 × 2, also 2 × 1 and larger | One or two selected cities, current weather, high/low and cache time |

Contributions and Code / Life are one row high and two columns wide. GitHub streak occupies one cell (1 × 1), with a centered auto-sized number and a short caption. The app provides an individual preview and Add button for each widget. You can also add them through the launcher's **Widgets → LetWidgets** list.

Contribution calendars use **your configured GitHub username**. Brighter squares mean more contributions; outlines mean data is unavailable. The small grid dims after a failed update and exposes the cached timestamp in its accessibility description. Tap the configured small grid to refresh. The larger calendar opens your GitHub profile.

## Shapes for every widget

Open **Widget shapes** in the app to choose **Rounded, Capsule, Arch, Pebble, Soft star, Bloom, Scallop, Clover or Flower** independently for GitHub + Server, Contributions, GitHub streak and Code / Life. The visual shape gallery and live previews show each contour. New clock-inspired options include a soft five-point star, six-petal bloom, twelve-wave scallop and four-lobed clover. Photo masks keep their proportions; wide data widgets use flatter lobes and safe insets so text remains inside the contour. Settings apply to every installed instance of that widget type; backgrounds and safe content insets adapt when resized. No shape/settings buttons are added to the home screen. Photos retain their nine image masks in **Choose photos & customize**.

## GitHub streak

Add **GitHub streak** from the app or the launcher widget list. Its default and minimum size is **1 × 1**; larger sizes remain available. Existing placements may retain their old launcher span after an update: resize the widget to one cell or remove and add it again. All nine surface shapes and in-app previews support the compact tile. It shares the configured GitHub username, cache and refresh schedule. Tap it to refresh, or to set up GitHub on a fresh install.

Streak means consecutive calendar days with any GitHub contribution activity (not just commits). If today's activity is zero, the run ending yesterday remains current until the day ends. Dates use the phone's local calendar date against GitHub's dated cells. A missing current day displays **—**, not a fabricated zero. Missing history behind an otherwise known run displays **N+** (at least N days). This also handles streaks that extend beyond the fetched calendar. Failed refreshes label known results **cached**; the accessibility description includes the cache time. GitHub reporting/time-zone delays can delay new activity.

## Code / Life setup

1. Open LetWidgets and tap **Allow Do Not Disturb access**.
2. Grant policy access in Android Settings, return and add **Code / Life**.
3. Tap **Code** to suppress notification interruptions, or **Life** to stop suppression.

**Code** configures the app's DND rule to suppress notification sounds, vibrations and visual effects. It explicitly allows media, games/navigation, alarms, system sounds and calls. **Neither button writes volume levels or changes the ringer mode.** The app no longer requests `MODIFY_AUDIO_SETTINGS`. Life deactivates only this app's rule on Android 10+; other system/app modes can still suppress notifications or audio.

On upgrade from 4.0, the existing rule's mute-all policy is replaced without activating a disabled rule. If 4.0 already set the phone's volume sliders to zero or selected silent ringing, restore them once using Android's volume/ringer controls: 4.1 deliberately does not write those settings. Historical volume snapshots are not applied by Code/Life.

Android 8–9 only expose a global DND policy. The app saves the previous notification policy/filter before Code and restores them on Life; repeated Code taps preserve the original snapshot. On those versions, switch back to Life before uninstalling. Modern Pixels use the app-owned rule instead.

DND suppresses interruptions; it does not delete notifications. Emergency alerts and DND-bypass exceptions remain controlled by Android. Granting access alone does not activate Code. No notification-reading or accessibility-service permission is needed.

References: [Android notification policy and rule ownership](https://developer.android.com/reference/android/app/NotificationManager), [ZenPolicy category and visual controls](https://developer.android.com/reference/android/service/notification/ZenPolicy.Builder).

## Calendar and server behavior

The public calendar is fetched without a token from `https://github.com/users/<username>/contributions`. The parser reads dates and activity levels from HTML; GitHub markup changes can require an update. ETag caching and HTTP 403/429 retry delays are supported. Contributions include more than commits; see [GitHub's description](https://docs.github.com/en/account-and-profile/concepts/contributions-on-your-profile).

Calendar refresh is approximately every 30 minutes while any data widget is installed. Android can delay background work to save battery. Manual requests have a 15-second cooldown. Removing one data widget keeps updates running for any remaining GitHub/server/streak widgets; removing all three types cancels recurring data work. The mode widget does not schedule network updates.

Server checks open a TCP connection to **your configured host and port** without login or application data. An open port does not guarantee service health. Timestamps describe the last check rather than continuous monitoring. The app preview may request a data refresh when opened.

No ads, analytics or intermediary server. Network connections go only to GitHub and the configured server. Calendar and sound snapshots are stored in private application preferences.

## Build and source

Requires Linux x86_64, Python 3.10+, JDK 17+, Android SDK Platform 35 / 36 and matching Build Tools 35.0.0 / 36.0.0. The builder can discover JDKs installed by JetBrains Toolbox. Missing SDK tools are downloaded from Google's official repository and checked against its published checksum and size metadata.

```sh
# Standalone release identity (preserve signing/standalone for updates):
python3 build.py --standalone
# Using an existing SDK 36 installation, without network:
python3 build.py --offline --compile-sdk 36 --build-tools 36.0.0 --standalone
# Original app identity: requires the original signing/release.p12 and password.txt:
python3 build.py --offline
# Pure Java tests, no device or network required:
python3 tests/run.py
```

Build output: `dist/LetWidgets-5.0-standalone.apk` (main app) or `dist/LetWidgets-5.0.apk` (original identity). The builder refuses to silently replace a missing original release key. Source archive: `dist/LetWidgets-source.zip`. Checksums: `dist/SHA256SUMS`. Keep the private `signing/` directory for future compatible updates; it is excluded from the source archive. If `signing/standalone/release.p12` is absent, a local `--standalone` build generates a fresh key in that folder; use the preserved key (or CI, which restores it from secrets) to keep in-place updates for existing installs. Android 8+; target API 35. No Gradle or third-party libraries required.

## Validation and device check

Checked: Java/resource compilation, DEX packaging, APK alignment and signature, compatibility with the previous signing certificate, English UI strings and all eight widget providers/sizes. Tests cover calendar dates/cache, 13/26-week alignment, notification-only Code/Life, permission denial, repeated taps, rule migration, legacy notification policy restoration, username/hostname/port validation, fresh settings, legacy migration and cache isolation when switching profiles (including failed cleanup and late writes).

Photo tests additionally cover rotation wraparound, manual/automatic timing, invalid import cleanup, independent private copies, path lookup confinement, and byte-identical ZIP export using JVM I/O fixtures. Android image decoding, shape rendering, picker interactions and launcher behavior require device checks.

Tests also cover streak grace for today, leap/year boundaries, incomplete history and stale current dates. The actual notification controller is compiled against test Android services (without an AudioManager API) and checked for category permissions, repeated taps, denied access, migration retries and legacy policy restoration. These fixtures cannot prove Android or Pixel behavior.

The new APK has **not been executed on a Pixel or emulator** here. Pure Java tests exercise the notification controller with fake Android services; they cannot prove Android's actual DND behavior. On your Pixel, check Code with a test notification while music is playing, then Life, and try Life while a separate system mode is active. Live GitHub/server access was not verified from this sandbox.


### Photos device acceptance checks

1. Install the standalone APK alongside 3.0; add Photos from the new app or launcher. Add JPEG, PNG and an EXIF-rotated portrait; cancel a picker once and confirm no change.
2. Resize the widget in portrait and landscape, try all nine shapes and monochrome. Check the preview and home-screen image, including a one-photo and empty album.
3. Tap both invisible edge zones, then the center: the displayed photo should open directly. Swipe both ways in the viewer. Rotate the phone during import and preview; return to settings.
4. Export to ZIP and compare originals; remove an album copy and verify the gallery original remains. Try an unavailable document and an interrupted export.
5. Set 15 minutes, then manual, reboot and check rotation with the expected Android scheduling delay. Add two photo widgets, remove one, then both; the other widgets must keep working.
6. Check the gray rounded surfaces of Contributions, GitHub + Server and Code / Life, including all nine shape choices, active modes and refreshing contributions.

### 4.1 device checks

- Update standalone 4.0 with 4.1, retaining photos and widget placements. Confirm that the photo has no gear or button background, with invisible full-height edge navigation and a central photo-opening zone.
- Try all nine neutral shapes for every non-photo widget at its minimum and enlarged sizes; inspect text and controls near curved edges.
- Add streak as the only data widget, refresh it, change username, then remove it; confirm scheduled data work follows widget presence.
- With media playing, note all volume sliders and ringer mode, tap Code, send a test notification, then tap Life. Music/alarm/call categories must remain allowed and sliders/ringer mode unchanged. Also test with another Android DND mode active.

### 4.2 device checks

Update standalone 4.0 / 4.1 with 4.2. Check taps in the upper, middle and lower parts of the left/right quarters and the center half. Confirm no arrows, shadows, controls or gear are visible on any photo shape, before and after resizing. Check an empty album, a one-photo album and TalkBack labels. Horizontal gestures on the home screen still belong to the launcher.

### 4.3 device checks

Add GitHub streak at 1 × 1 and try Rounded, Capsule, Arch and Pebble. Check 0, 1, three-digit counts, N+, cached, no-data and unconfigured states; the short visible caption is complemented by the full accessibility description. Resize an existing 2 × 1 streak to 1 × 1, or re-add it if the launcher retains its old span.

## Automatic GitHub releases

[The release workflow](../../../.github/workflows/devwidgets-release.yml) runs on **every pushed tag**, including tags with slashes. It runs the Java and release-automation tests, builds a fresh standalone APK, verifies its signature/alignment, creates a draft release with GitHub-generated notes plus a commit list, uploads the APK, source ZIP and `SHA256SUMS`, then publishes it. Failed uploads leave a draft rather than an incomplete public release. Reruns can resume a draft; an already published release is never overwritten.

**Repository releases and app versions are separate.** A repository tag such as `v3.1.0` produces an APK with version name `3.1.0`. It does not replace the checked-in 5.0 standalone APK. Android compares the signing identity and numeric version code, not the display name. See the [release checklist](../../../docs/RELEASING.md) before pushing any tag.

One-time setup: in the repository's **Settings → Secrets and variables → Actions**, create:

| Secret | Value |
| --- | --- |
| `DEVWIDGETS_KEYSTORE_BASE64` | Base64 of the existing `apps/android/letwidgets/signing/standalone/release.p12` |
| `DEVWIDGETS_KEYSTORE_PASSWORD` | Contents of `apps/android/letwidgets/signing/standalone/password.txt` |

Using an authenticated GitHub CLI from the repository root (these commands pipe secrets directly, without printing them):

```sh
base64 -w0 apps/android/letwidgets/signing/standalone/release.p12 | gh secret set DEVWIDGETS_KEYSTORE_BASE64 --repo ra1zzzengpt/Homelet
gh secret set DEVWIDGETS_KEYSTORE_PASSWORD --repo ra1zzzengpt/Homelet < apps/android/letwidgets/signing/standalone/password.txt
```

**5.0 certificate SHA-256:** `34d014465165ab0efdb61d2f568e23d344f38d2703eb9bdfdebe98652bc0ca24`. Preserve the matching private key and password outside Git. Before publishing an update check that CI uses this certificate, not the archived 4.x identity. Do not discard existing keys. Use `--require-signing-key` for subsequent builds. CI refuses to generate a replacement key, stores the restored signing material only in runner temporary storage, and removes it in an `always()` cleanup step. Only the newly built APK, source ZIP and checksums are uploaded; signing files are never release assets.

Commit the changes and verify the release commit first. Do not push an example tag to test CI: it would publish a real release.

The APK version name comes from the tag (`v4.4.0` → `4.4.0`); other tag names are converted to safe filenames. Android's version code is `1000 + GITHUB_RUN_NUMBER`, so subsequent workflow runs are installable updates independent of tag spelling. Rerunning the same workflow run preserves its version code. Keep this workflow's run counter continuous; after installing CI builds, local builds also need a higher `--version-code` to upgrade them.

Release source archives contain `BUILD-INFO.json` with the effective version and SDK arguments; tagged builds do not modify the source manifest. Use its values with `build.py --version-name ... --version-code ... --standalone` to reproduce that version. `--output-dir` lets CI isolate fresh artifacts from older APKs checked into `dist/`.

No release has been published by this local change. The workflow takes effect after it and the required app sources are committed/pushed and the two repository secrets are configured. GitHub's generated notes behavior is documented in [the release CLI](https://cli.github.com/manual/gh_release_create).

Contributions to this Android app are recorded in [CONTRIBUTORS.md](CONTRIBUTORS.md).
