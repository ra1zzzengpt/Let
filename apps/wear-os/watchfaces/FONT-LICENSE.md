# Let Display font

Let Display is a renamed, modified numeric subset of **Inter**, copyright 2020 The Inter Project Authors (https://github.com/rsms/inter), licensed under the SIL Open Font License 1.1. It is not Apple's San Francisco font.

The full license is bundled in the APK as `res/raw/inter_license.txt` and in the source tree at [inter_license.txt](app/src/main/res/raw/inter_license.txt).

Source: https://raw.githubusercontent.com/google/fonts/main/ofl/inter/Inter%5Bopsz,wght%5D.ttf

Upstream font version: `Version 4.001;git-66647c0bb`.

Source SHA-256: `29160a80ff49ddcab2c97711247e08b1fab27a484a329ce8b813d820dc559031`.

Modifications: static Light weight 300 / Display optical size 32; numeric subset with tabular advances; footless 1 and open 4; smaller raised round colon dots; eight stem-height masters which extend the glyphs while preserving terminal and crossbar stroke thickness; adjusted vertical metrics and renamed font families. All modified font binaries remain under the SIL Open Font License.

The reproducible generator is [build_clock_fonts.py](../../android/letwidgets/tools/build_clock_fonts.py). Rebuilding the fonts requires fonttools and the matching source above; normal APK builds use the committed TTF resources and need neither fonttools nor network access.

Pixel variant: weight 380, Display optical size 32, height master 400,
rebuilt from the same Inter source with tools/pixel_font.py.
The original Stretch variant retains weight 300. Both remain under SIL OFL.

## Pixel 1.2 — Let Round

Pixel 1.2 uses a renamed numeric subset of open Google Sans Flex, under SIL OFL.
Source repository: https://github.com/googlefonts/googlesans-flex
Commit: `36d7d7ffbe234e65781a937ef992cd6280f75a24`.
Source file: `documentation/demo-fonts/GoogleSansFlex[GRAD,ROND,opsz,slnt,wdth,wght]18B12.ttf`.
SHA256: `4bab8b64b2db6e648359da5bb8c4efed2056465acba7f10e1d0ec6416bc19a82`.

Static axes: wght 650, wdth 90, opsz 144, ROND 100, GRAD 0, slnt 0.
Modifications: numeric subset, tight vertical metrics, renamed Let Round.
Generator: `tools/pixel_round_font.py`; requires fonttools.
License included in the APK: [google_sans_license.txt](pixel/src/main/res/raw/google_sans_license.txt).
This is an independent Let watch face, not an official Google Pixel watch face.

## Bubble 1.0 — Let Bubble

Bubble uses the same pinned Google Sans Flex source and SIL OFL license listed
above. Static axes: wght 900, wdth 100, opsz 144, ROND 0, GRAD 0, slnt 0.
The heavy oval digits and flat terminals follow the shape reference in
`clock.jpg`; individual rotation, overlap and colors are defined in WFF XML.
Modifications: numeric subset, tight vertical metrics, renamed Let Bubble.
Generator: `tools/pixel_round_font.py SOURCE --bubble` (fonttools).
License bundled with the APK: [google_sans_license.txt](bubble/src/main/res/raw/google_sans_license.txt).
