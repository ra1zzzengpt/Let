import dev.let.minimap.MinimapLayout;
import dev.let.minimap.MinimapRaster;
import java.awt.Color;
import java.awt.image.BufferedImage;
import java.util.List;

public final class Tests {
    public static void main(String[] args) {
        testShortFileLayout();
        testLongFileProportionalScroll();
        testDragAndClickConversion();
        testEdgeCases();
        testRasterRenderingAndSyntaxColors();
        testMonochromeAndTabs();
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

    private static void testRasterRenderingAndSyntaxColors() {
        Color bg = new Color(0x1f1f1f);
        Color fg = new Color(0xe3e3e3);
        int redRgb = 0xff5555;
        var lines = List.of(
                new MinimapRaster.LineData("    fn main() {", List.of(new MinimapRaster.Span(4, 6, redRgb)), false),
                new MinimapRaster.LineData("", List.of(), false),
                new MinimapRaster.LineData("    return 0;", List.of(), true)
        );

        BufferedImage img = MinimapRaster.render(lines, 0, 112, 60, 3, 0, 4, bg, fg, true);
        assert img.getWidth() == 112 && img.getHeight() == 60;

        // Indentation spaces (columns 0..3) stay background.
        assert img.getRGB(MinimapRaster.PADDING_X, 0) == bg.getRGB();

        // Keyword 'fn' starts at col 4 -> px = 6 + 4*2 = 14, should have strong red channel.
        int kwPixel = img.getRGB(MinimapRaster.PADDING_X + 4 * 2, 0);
        int kwRed = (kwPixel >>> 16) & 0xff;
        int kwBlue = kwPixel & 0xff;
        assert kwRed > kwBlue + 80 : "Expected red syntax tint, got " + Integer.toHexString(kwPixel);

        // Blank line 1 (py = 3) stays background.
        assert img.getRGB(MinimapRaster.PADDING_X + 4 * 2, 3) == bg.getRGB();

        // Line 2 (py = 6) renders default foreground text.
        int textPixel = img.getRGB(MinimapRaster.PADDING_X + 4 * 2, 6);
        assert textPixel != bg.getRGB();
    }

    private static void testMonochromeAndTabs() {
        Color bg = new Color(0x1f1f1f);
        Color fg = new Color(0xd0e8ff);
        var lines = List.of(
                new MinimapRaster.LineData("\tabc", List.of(new MinimapRaster.Span(1, 4, 0x33cc66)), false)
        );
        BufferedImage mono = MinimapRaster.render(lines, 0, 100, 20, 3, 0, 4, bg, fg, false);
        // Tab advances to column 4 -> columns 0..3 stay background, col 4 is painted.
        assert mono.getRGB(MinimapRaster.PADDING_X, 0) == bg.getRGB();
        int px = mono.getRGB(MinimapRaster.PADDING_X + 4 * 2, 0);
        assert px != bg.getRGB();
        int r = (px >>> 16) & 0xff;
        int g = (px >>> 8) & 0xff;
        int b = px & 0xff;
        assert Math.abs(r - g) <= 1 && Math.abs(g - b) <= 1 : "Expected monochrome pixel, got " + Integer.toHexString(px);
    }
}
