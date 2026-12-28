import dev.let.minimap.MinimapLayout;
import dev.let.minimap.MinimapRaster;
import dev.let.minimap.MinimapRaster.ScaleSpec;
import java.awt.Color;
import java.awt.image.BufferedImage;
import java.util.List;

public final class Tests {
    public static void main(String[] args) {
        testShortFileLayout();
        testLongFileProportionalScroll();
        testDragAndClickConversion();
        testEdgeCases();
        testResizeHitTestingAndClamping();
        testCharacterAtlasRenderingAndSyntaxColors();
        testHiDpiAndScaleSpecs();
        testBlockModeAndLongLines();
        testMonochromeTabsAndUnicode();
    }

    private static void testShortFileLayout() {
        // 50 lines * 3 px = 150 px content inside 600 px minimap -> no map scroll.
        MinimapLayout top = MinimapLayout.compute(50, 3, 600, 0, 400, 1000, 20);
        assert top.mapScrollY == 0;
        assert top.firstVisibleLine == 0;
        assert top.lastVisibleLine == 49;
        assert top.sliderTop == 0;
        assert top.sliderHeight == 60; // 20 visible lines * 3 px
        assert top.inSlider(30);
        assert !top.inSlider(80);
        assert top.yToLine(15) == 5;
        assert top.lineToY(10) == 30;

        // Scrolled to bottom of short file (600px max scroll = line 30 at top).
        MinimapLayout bottom = MinimapLayout.compute(50, 3, 600, 600, 400, 1000, 20);
        assert bottom.mapScrollY == 0;
        assert bottom.sliderTop == 90; // 150 - 60
        assert bottom.sliderHeight == 60;
    }

    private static void testLongFileProportionalScroll() {
        // 2000 lines * 3 px = 6000 px minimap inside 600 px panel -> maxMapScroll = 5400 px.
        int totalLines = 2000;
        int linePx = 20;
        int contentH = totalLines * linePx; // 40000
        int viewH = 600; // 30 visible lines -> sliderH = 90
        int maxScroll = contentH - viewH;

        MinimapLayout top = MinimapLayout.compute(totalLines, 3, 600, 0, viewH, contentH, linePx);
        assert top.mapScrollY == 0;
        assert top.sliderTop == 0;
        assert top.sliderHeight == 90;
        assert top.firstVisibleLine == 0;
        assert top.lastVisibleLine <= 205; // Only visible slice rendered!

        MinimapLayout mid = MinimapLayout.compute(totalLines, 3, 600, maxScroll / 2, viewH, contentH, linePx);
        assert Math.abs(mid.mapScrollY - 2700) <= 1;
        assert Math.abs(mid.sliderTop - (600 - 90) / 2) <= 1;
        assert mid.firstVisibleLine >= 899 && mid.firstVisibleLine <= 901;

        MinimapLayout end = MinimapLayout.compute(totalLines, 3, 600, maxScroll, viewH, contentH, linePx);
        assert end.mapScrollY == 5400;
        assert end.sliderTop == 600 - 90;
        assert end.lastVisibleLine == totalLines - 1;
    }

    private static void testDragAndClickConversion() {
        int totalLines = 1000;
        int linePx = 20;
        int contentH = totalLines * linePx;
        int viewH = 400;
        int maxScroll = contentH - viewH;

        MinimapLayout layout = MinimapLayout.compute(totalLines, 3, 500, 0, viewH, contentH, linePx);
        assert layout.sliderTopToEditorScrollY(0, viewH, contentH, linePx) == 0;
        assert layout.sliderTopToEditorScrollY(500 - layout.sliderHeight, viewH, contentH, linePx) == maxScroll;

        // Clicking line 50 (y = 150) should center line 50 in the 400px viewport.
        int clickScroll = layout.clickToEditorScrollY(150, viewH, contentH, linePx);
        assert clickScroll == 50 * linePx - viewH / 2 + linePx / 2;

        // Clicking near top clamps to 0.
        assert layout.clickToEditorScrollY(0, viewH, contentH, linePx) == 0;
    }

    private static void testEdgeCases() {
        MinimapLayout empty = MinimapLayout.compute(0, 3, 400, 0, 400, 20, 20);
        assert empty.totalLines == 1;
        assert empty.sliderTop == 0;
        assert empty.yToLine(399) == 0;
        assert empty.sliderTopToEditorScrollY(50, 400, 20, 20) == 0;
    }

    private static void testResizeHitTestingAndClamping() {
        // Right-side minimap: inner edge is at x = 0, corners at bottom-left and top-left.
        assert MinimapLayout.hitTestResize(10, 592, 124, 600, true) == MinimapLayout.ResizeZone.BOTTOM_CORNER;
        assert MinimapLayout.hitTestResize(8, 6, 124, 600, true) == MinimapLayout.ResizeZone.TOP_CORNER;
        assert MinimapLayout.hitTestResize(2, 300, 124, 600, true) == MinimapLayout.ResizeZone.EDGE;
        assert MinimapLayout.hitTestResize(40, 300, 124, 600, true) == MinimapLayout.ResizeZone.NONE;
        assert MinimapLayout.hitTestResize(120, 595, 124, 600, true) == MinimapLayout.ResizeZone.NONE;

        // Left-side minimap: inner edge is at x = width - 1, corners at bottom-right and top-right.
        assert MinimapLayout.hitTestResize(118, 592, 124, 600, false) == MinimapLayout.ResizeZone.BOTTOM_CORNER;
        assert MinimapLayout.hitTestResize(120, 5, 124, 600, false) == MinimapLayout.ResizeZone.TOP_CORNER;
        assert MinimapLayout.hitTestResize(122, 300, 124, 600, false) == MinimapLayout.ResizeZone.EDGE;
        assert MinimapLayout.hitTestResize(2, 300, 124, 600, false) == MinimapLayout.ResizeZone.NONE;

        // Dragging left (-100px) on a right-side minimap widens it by 100px.
        assert MinimapLayout.computeResizedWidth(124, -100, true, 1200, 56, 520, 160) == 224;
        // Dragging right (+100px) on a left-side minimap widens it by 100px.
        assert MinimapLayout.computeResizedWidth(124, 100, false, 1200, 56, 520, 160) == 224;
        // Clamped to minWidth and maxWidth.
        assert MinimapLayout.computeResizedWidth(124, 200, true, 1200, 56, 520, 160) == 56;
        assert MinimapLayout.computeResizedWidth(124, -800, true, 1200, 56, 520, 160) == 520;
        // Respects containerWidth - minEditorWidth so editor never collapses.
        assert MinimapLayout.computeResizedWidth(124, -400, true, 400, 56, 520, 160) == 240;
    }

    private static void testCharacterAtlasRenderingAndSyntaxColors() {
        Color bg = new Color(0x1e1e1e);
        Color fg = new Color(0xd4d4d4);
        int redRgb = 0xff5555;
        var lines = List.of(
                new MinimapRaster.LineData("    fn main() {", List.of(new MinimapRaster.Span(4, 6, redRgb)), false),
                new MinimapRaster.LineData("", List.of(), false),
                new MinimapRaster.LineData("    return 0;", List.of(), true)
        );

        ScaleSpec scale = ScaleSpec.SCALE_1_5X; // charWidth = 2, glyphHeight = 3, lineStep = 4
        BufferedImage img = MinimapRaster.render(lines, 0, 124, 60, scale, 0, 4, bg, fg, true, true, 1);
        assert img.getWidth() == 124 && img.getHeight() == 60;

        // Indentation spaces (columns 0..3) stay exact editor background.
        assert img.getRGB(MinimapRaster.PADDING_X, 0) == bg.getRGB();

        // Keyword 'fn' starts at col 4 -> px = PADDING_X + 4*2; check ink inside glyph cell has red syntax tint.
        int baseX = MinimapRaster.PADDING_X + 4 * scale.charWidth();
        int maxRedLead = 0;
        for (int dy = 0; dy < scale.glyphHeight(); dy++) {
            for (int dx = 0; dx < scale.charWidth(); dx++) {
                int pixel = img.getRGB(baseX + dx, dy);
                int r = (pixel >>> 16) & 0xff;
                int b = pixel & 0xff;
                maxRedLead = Math.max(maxRedLead, r - b);
            }
        }
        assert maxRedLead > 60 : "Expected strong red syntax tint, got lead " + maxRedLead;

        // Blank line 1 (py = 4) stays background.
        assert img.getRGB(baseX, scale.lineStep()) == bg.getRGB();

        // Line 2 (py = 8) renders non-background foreground pixels.
        boolean foundText = false;
        for (int dy = 0; dy < scale.glyphHeight(); dy++) {
            for (int dx = 0; dx < scale.charWidth() * 6; dx++) {
                if (img.getRGB(baseX + dx, scale.lineStep() * 2 + dy) != bg.getRGB()) {
                    foundText = true;
                }
            }
        }
        assert foundText : "Expected line 2 text to render";
    }

    private static void testHiDpiAndScaleSpecs() {
        Color bg = new Color(0x1e1e1e);
        Color fg = new Color(0xe0e0e0);
        var lines = List.of(new MinimapRaster.LineData("M.M", List.of(), false));

        // 2x HiDPI renderScale produces 2x physical dimensions.
        BufferedImage hidpi = MinimapRaster.render(lines, 0, 124, 40, ScaleSpec.SCALE_1X, 0, 4, bg, fg, true, true, 2);
        assert hidpi.getWidth() == 248 && hidpi.getHeight() == 80;

        // Character shapes differ: 'M' has stronger top-row density than '.' (bottom dot).
        int mX = MinimapRaster.PADDING_X * 2;
        int dotX = mX + ScaleSpec.SCALE_1X.charWidth() * 2;
        int mTopSum = pixelLuma(hidpi.getRGB(mX, 0)) + pixelLuma(hidpi.getRGB(mX + 1, 0));
        int dotTopSum = pixelLuma(hidpi.getRGB(dotX, 0)) + pixelLuma(hidpi.getRGB(dotX + 1, 0));
        assert mTopSum > dotTopSum : "Expected 'M' to have more top-row ink than '.'";
    }

    private static void testBlockModeAndLongLines() {
        Color bg = new Color(0x1e1e1e);
        Color fg = new Color(0xd4d4d4);
        String longLine = " ".repeat(250) + "TAIL";
        var lines = List.of(new MinimapRaster.LineData(longLine, List.of(), false));

        // Stretched 320px minimap at 1x scale fits > 300 columns -> column 250 must render!
        assert MinimapRaster.maxColumnsForWidth(320, ScaleSpec.SCALE_1X) >= 300;
        BufferedImage wide = MinimapRaster.render(lines, 0, 320, 20, ScaleSpec.SCALE_1X, 0, 4, bg, fg, true, false, 1);
        assert wide.getRGB(MinimapRaster.PADDING_X + 250, 0) != bg.getRGB();
        assert wide.getRGB(MinimapRaster.PADDING_X + 10, 0) == bg.getRGB();
    }

    private static void testMonochromeTabsAndUnicode() {
        Color bg = new Color(0x1f1f1f);
        Color fg = new Color(0xd0e8ff);
        var lines = List.of(
                new MinimapRaster.LineData("\tПривет", List.of(new MinimapRaster.Span(1, 7, 0x33cc66)), false)
        );
        ScaleSpec scale = ScaleSpec.SCALE_1_5X;
        BufferedImage mono = MinimapRaster.render(lines, 0, 120, 20, scale, 0, 4, bg, fg, false, true, 1);
        // Tab advances to column 4 -> columns 0..3 stay background.
        assert mono.getRGB(MinimapRaster.PADDING_X, 0) == bg.getRGB();
        int baseX = MinimapRaster.PADDING_X + 4 * scale.charWidth();
        boolean sawMonoInk = false;
        for (int dy = 0; dy < scale.glyphHeight(); dy++) {
            for (int dx = 0; dx < scale.charWidth(); dx++) {
                int px = mono.getRGB(baseX + dx, dy);
                if (px != bg.getRGB()) {
                    sawMonoInk = true;
                    int r = (px >>> 16) & 0xff;
                    int g = (px >>> 8) & 0xff;
                    int b = px & 0xff;
                    assert Math.abs(r - g) <= 1 && Math.abs(g - b) <= 1 : "Expected monochrome pixel, got " + Integer.toHexString(px);
                }
            }
        }
        assert sawMonoInk : "Expected Cyrillic Unicode characters to render";
    }

    private static int pixelLuma(int argb) {
        int r = (argb >>> 16) & 0xff;
        int g = (argb >>> 8) & 0xff;
        int b = argb & 0xff;
        return r + g + b;
    }
}
