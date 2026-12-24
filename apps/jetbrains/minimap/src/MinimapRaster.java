package dev.let.minimap;

import java.awt.Color;
import java.awt.image.BufferedImage;
import java.awt.image.DataBufferInt;
import java.util.List;

/**
 * Fast pixel-block code minimap rasterizer writing directly into an ARGB int buffer.
 *
 * <p>Each non-whitespace character renders as a crisp micro-block preserving
 * indentation, line lengths, blank lines and syntax colors so developers can
 * recognize the visual silhouette of their code at a glance.
 */
public final class MinimapRaster {
    public record Span(int start, int end, int rgb) {}
    public record LineData(String text, List<Span> spans, boolean folded) {}

    public static final int PADDING_X = 6;

    private MinimapRaster() {}

    public static int blendRgb(int fgRgb, int bgRgb, int alpha255) {
        int inv = 255 - alpha255;
        int r = (((fgRgb >>> 16) & 0xff) * alpha255 + ((bgRgb >>> 16) & 0xff) * inv + 127) / 255;
        int g = (((fgRgb >>> 8) & 0xff) * alpha255 + ((bgRgb >>> 8) & 0xff) * inv + 127) / 255;
        int b = ((fgRgb & 0xff) * alpha255 + (bgRgb & 0xff) * inv + 127) / 255;
        return 0xff000000 | (r << 16) | (g << 8) | b;
    }

    public static int toMonochrome(int rgb) {
        int r = (rgb >>> 16) & 0xff;
        int g = (rgb >>> 8) & 0xff;
        int b = rgb & 0xff;
        int lum = (2126 * r + 7152 * g + 722 * b + 5000) / 10000;
        return (lum << 16) | (lum << 8) | lum;
    }

    /**
     * Render a slice of visual lines starting at {@code startVisualLine} into a
     * {@link BufferedImage} of dimensions {@code width x height}.
     */
    public static BufferedImage render(
            List<LineData> lines,
            int startVisualLine,
            int width,
            int height,
            int lineStep,
            int mapScrollY,
            int tabSize,
            Color background,
            Color defaultForeground,
            boolean syntaxColors
    ) {
        int w = Math.max(1, width);
        int h = Math.max(1, height);
        int step = Math.max(1, lineStep);
        int tab = Math.max(1, Math.min(16, tabSize));
        int bgRgb = background.getRGB() & 0x00ffffff;
        int fgRgb = (syntaxColors ? defaultForeground.getRGB() : toMonochrome(defaultForeground.getRGB())) & 0x00ffffff;

        BufferedImage image = new BufferedImage(w, h, BufferedImage.TYPE_INT_ARGB);
        int[] pixels = ((DataBufferInt) image.getRaster().getDataBuffer()).getData();
        int bgOpaque = 0xff000000 | bgRgb;
        java.util.Arrays.fill(pixels, bgOpaque);

        int glyphH = step <= 2 ? 1 : (step == 3 ? 2 : 3);
        int glyphW = step <= 2 ? 1 : 2;
        int maxCols = Math.max(1, (w - PADDING_X * 2) / glyphW);

        for (int i = 0; i < lines.size(); i++) {
            LineData line = lines.get(i);
            int visualLine = startVisualLine + i;
            int py = visualLine * step - mapScrollY;
            if (py + glyphH <= 0) continue;
            if (py >= h) break;

            String text = line.text();
            if (text.isEmpty()) continue;

            List<Span> spans = line.spans();
            int spanIndex = 0;
            int col = 0;
            int len = text.length();

            for (int pos = 0; pos < len && col < maxCols; pos++) {
                char ch = text.charAt(pos);
                if (ch == '\t') {
                    int nextTab = ((col / tab) + 1) * tab;
                    col = nextTab;
                    continue;
                }
                if (ch <= ' ') {
                    col++;
                    continue;
                }

                int ink = fgRgb;
                if (syntaxColors && spans != null && !spans.isEmpty()) {
                    while (spanIndex < spans.size() && spans.get(spanIndex).end() <= pos) {
                        spanIndex++;
                    }
                    if (spanIndex < spans.size()) {
                        Span span = spans.get(spanIndex);
                        if (span.start() <= pos && pos < span.end()) {
                            ink = span.rgb() & 0x00ffffff;
                        }
                    }
                }

                // Slightly dimmer for punctuation/brackets, fuller for identifiers/keywords
                int alpha = isPunctuation(ch) ? 145 : 210;
                int color = blendRgb(ink, bgRgb, alpha);
                int px = PADDING_X + col * glyphW;
                paintBlock(pixels, w, h, px, py, glyphW, glyphH, color);
                col++;
            }

            if (line.folded() && col + 2 < maxCols) {
                int dotColor = blendRgb(fgRgb, bgRgb, 190);
                int px = PADDING_X + Math.min(col + 1, maxCols - 3) * glyphW;
                for (int d = 0; d < 3; d++) {
                    paintBlock(pixels, w, h, px + d * (glyphW + 1), py, Math.max(1, glyphW - 1), glyphH, dotColor);
                }
            }
        }
        return image;
    }

    private static boolean isPunctuation(char ch) {
        return ch == '{' || ch == '}' || ch == '(' || ch == ')' || ch == '[' || ch == ']'
                || ch == ';' || ch == ',' || ch == '.' || ch == ':';
    }

    private static void paintBlock(int[] pixels, int w, int h, int x, int y, int bw, int bh, int argb) {
        int x0 = Math.max(0, x);
        int y0 = Math.max(0, y);
        int x1 = Math.min(w, x + bw);
        int y1 = Math.min(h, y + bh);
        for (int yy = y0; yy < y1; yy++) {
            int row = yy * w;
            for (int xx = x0; xx < x1; xx++) {
                pixels[row + xx] = argb;
            }
        }
    }
}
