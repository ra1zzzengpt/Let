# Let Display font

Let Display is a renamed, modified numeric subset of **Inter**, copyright 2020 The Inter Project Authors (https://github.com/rsms/inter), licensed under the SIL Open Font License 1.1. It is not Apple's San Francisco font.

The full license is bundled in the APK as `res/raw/inter_license.txt` and in the source tree at [inter_license.txt](src/main/res/raw/inter_license.txt).

Source: https://raw.githubusercontent.com/google/fonts/main/ofl/inter/Inter%5Bopsz,wght%5D.ttf

Upstream font version: `Version 4.001;git-66647c0bb`.

Source SHA-256: `29160a80ff49ddcab2c97711247e08b1fab27a484a329ce8b813d820dc559031`.

Modifications: static Light weight 300 / Display optical size 32; numeric subset with tabular advances; footless 1 and open 4; smaller raised round colon dots; eight stem-height masters which extend the glyphs while preserving terminal and crossbar stroke thickness; adjusted vertical metrics and renamed font families. All modified font binaries remain under the SIL Open Font License.

The reproducible generator is [build_clock_fonts.py](../tools/build_clock_fonts.py). Rebuilding the fonts requires fonttools and the matching source above; normal APK builds use the committed TTF resources and need neither fonttools nor network access.
