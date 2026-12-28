package dev.let.minimap;

import java.awt.Color;
import java.awt.Font;
import java.awt.FontMetrics;
import java.awt.Graphics2D;
import java.awt.RenderingHints;
import java.awt.image.BufferedImage;
import java.awt.image.DataBufferInt;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/**
 * High-speed VS Code-style code minimap rasterizer writing directly into an
 * ARGB int buffer.
 *
 * <p>In character mode (default, matching VS Code's {@code renderCharacters}),
 * characters are rendered from a pre-sampled, contrast-boosted miniature glyph
 * atlas so indentation, ascenders, descenders, punctuation and word boundaries
 * read like crisp miniature code rather than uniform solid blocks. A refined
 * block mode is also supported.
 */
public final class MinimapRaster {
    public record Span(int start, int end, int rgb) {}
    public record LineData(String text, List<Span> spans, boolean folded) {}

    public record ScaleSpec(int level, String label, int charWidth, int glyphHeight, int lineStep) {
        public static final ScaleSpec SCALE_1X = new ScaleSpec(1, "1x", 1, 2, 3);
        public static final ScaleSpec SCALE_1_5X = new ScaleSpec(2, "1.5x", 2, 3, 4);
        public static final ScaleSpec SCALE_2X = new ScaleSpec(3, "2x", 3, 4, 5);
        public static final ScaleSpec SCALE_3X = new ScaleSpec(4, "3x", 4, 6, 7);

        public static ScaleSpec forLevel(int level) {
            return switch (level) {
                case 2 -> SCALE_1_5X;
                case 3 -> SCALE_2X;
                case 4 -> SCALE_3X;
                default -> SCALE_1X;
            };
        }
    }

    public static final int PADDING_X = 8;

    private static final int ASCII_START = 33;
    private static final int ASCII_END = 126;
    private static final int ASCII_COUNT = ASCII_END - ASCII_START + 1;
    private static final int MAX_UNICODE_CACHE = 512;

    private static final Map<Long, GlyphAtlas> ATLAS_CACHE = new ConcurrentHashMap<>();

    private MinimapRaster() {}

    public static int maxColumnsForWidth(int width, ScaleSpec scale) {
        return Math.max(1, (width - PADDING_X * 2) / Math.max(1, scale.charWidth()));
    }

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
     * {@link BufferedImage} of physical dimensions {@code (width * renderScale) x (height * renderScale)}.
     */
    public static BufferedImage render(
            List<LineData> lines,
            int startVisualLine,
            int width,
            int height,
            ScaleSpec scale,
            int mapScrollY,
            int tabSize,
            Color background,
            Color defaultForeground,
            boolean syntaxColors,
            boolean renderCharacters,
            int renderScale
    ) {
        int rScale = Math.max(1, Math.min(2, renderScale));
        int w = Math.max(1, width * rScale);
        int h = Math.max(1, height * rScale);
        int step = Math.max(1, scale.lineStep()) * rScale;
        int gw = Math.max(1, scale.charWidth()) * rScale;
        int gh = Math.max(1, scale.glyphHeight()) * rScale;
        int padX = PADDING_X * rScale;
        int scrollY = mapScrollY * rScale;
        int tab = Math.max(1, Math.min(16, tabSize));

        int bgRgb = background.getRGB() & 0x00ffffff;
        int fgRgb = (syntaxColors ? defaultForeground.getRGB() : toMonochrome(defaultForeground.getRGB())) & 0x00ffffff;

        BufferedImage image = new BufferedImage(w, h, BufferedImage.TYPE_INT_ARGB);
        int[] pixels = ((DataBufferInt) image.getRaster().getDataBuffer()).getData();
        Arrays.fill(pixels, 0xff000000 | bgRgb);

        int maxCols = Math.max(1, (w - padX * 2) / gw);
        GlyphAtlas atlas = renderCharacters ? getAtlas(gw, gh) : null;

        for (int i = 0; i < lines.size(); i++) {
            LineData line = lines.get(i);
            int visualLine = startVisualLine + i;
            int py = visualLine * step - scrollY;
            if (py + gh <= 0) continue;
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
                    col = ((col / tab) + 1) * tab;
                    continue;
                }
                if (ch <= ' ' || Character.isWhitespace(ch)) {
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

                int px = padX + col * gw;
                if (renderCharacters) {
                    int[] mask = atlas.maskFor(ch);
                    paintGlyph(pixels, w, h, px, py, gw, gh, mask, ink, bgRgb);
                } else {
                    paintStyledBlock(pixels, w, h, px, py, gw, gh, ch, ink, bgRgb);
                }
                col++;
            }

            if (line.folded() && col + 2 < maxCols) {
                int dotColor = blendRgb(fgRgb, bgRgb, 150);
                int dotW = Math.max(1, rScale);
                int dotH = Math.max(1, rScale);
                int dotY = py + Math.max(0, gh - dotH);
                int baseX = padX + Math.min(col + 1, maxCols - 3) * gw;
                for (int d = 0; d < 3; d++) {
                    paintSolid(pixels, w, h, baseX + d * (dotW + rScale), dotY, dotW, dotH, dotColor);
                }
            }
        }
        return image;
    }

    private static GlyphAtlas getAtlas(int gw, int gh) {
        long key = (((long) gw) << 32) | (gh & 0xffffffffL);
        return ATLAS_CACHE.computeIfAbsent(key, k -> new GlyphAtlas(gw, gh));
    }

    private static void paintGlyph(
            int[] pixels, int w, int h,
            int x, int y, int gw, int gh,
            int[] mask, int inkRgb, int bgRgb
    ) {
        int idx = 0;
        for (int dy = 0; dy < gh; dy++) {
            int yy = y + dy;
            if (yy < 0 || yy >= h) {
                idx += gw;
                continue;
            }
            int row = yy * w;
            for (int dx = 0; dx < gw; dx++) {
                int alpha = mask[idx++];
                if (alpha <= 6) continue;
                int xx = x + dx;
                if (xx >= 0 && xx < w) {
                    pixels[row + xx] = blendRgb(inkRgb, bgRgb, alpha);
                }
            }
        }
    }

    private static void paintStyledBlock(
            int[] pixels, int w, int h,
            int x, int y, int gw, int gh,
            char ch, int inkRgb, int bgRgb
    ) {
        int bw = gw >= 3 ? gw - 1 : gw;
        if (isPunctuation(ch)) {
            int bh = Math.max(1, gh / 2);
            int color = blendRgb(inkRgb, bgRgb, 130);
            paintSolid(pixels, w, h, x, y + gh - bh, bw, bh, color);
        } else {
            int color = blendRgb(inkRgb, bgRgb, 196);
            paintSolid(pixels, w, h, x, y, bw, gh, color);
        }
    }

    private static void paintSolid(int[] pixels, int w, int h, int x, int y, int bw, int bh, int argb) {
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

    private static boolean isPunctuation(char ch) {
        return ch == '{' || ch == '}' || ch == '(' || ch == ')' || ch == '[' || ch == ']'
                || ch == ';' || ch == ',' || ch == '.' || ch == ':' || ch == '-' || ch == '_';
    }

    /**
     * Contrast-boosted miniature glyph alpha atlas sampled from a monospace font,
     * mirroring VS Code's {@code MinimapCharRenderer} downsampling pipeline.
     */
    private static final class GlyphAtlas {
        private final int gw;
        private final int gh;
        private final int[][] ascii;
        private final Map<Character, int[]> extra;

        private final int sampleScale;
        private final int sw;
        private final int sh;
        private final Font sampleFont;

        GlyphAtlas(int gw, int gh) {
            this.gw = gw;
            this.gh = gh;
            this.sampleScale = Math.max(6, Math.min(12, 24 / Math.max(1, gh)));
            this.sw = gw * sampleScale;
            this.sh = gh * sampleScale;
            int fontSize = Math.max(11, Math.round(sh * 0.88f));
            this.sampleFont = new Font(Font.MONOSPACED, Font.BOLD, fontSize);
            this.ascii = new int[ASCII_COUNT][];
            this.extra = new LinkedHashMap<>(64, 0.75f, true) {
                @Override
                protected boolean removeEldestEntry(Map.Entry<Character, int[]> eldest) {
                    return size() > MAX_UNICODE_CACHE;
                }
            };

            BufferedImage scratch = new BufferedImage(sw, sh, BufferedImage.TYPE_INT_ARGB);
            Graphics2D g2 = scratch.createGraphics();
            try {
                configureGraphics(g2);
                for (int c = ASCII_START; c <= ASCII_END; c++) {
                    ascii[c - ASCII_START] = rasterizeChar(scratch, g2, (char) c);
                }
            } finally {
                g2.dispose();
            }
        }

        int[] maskFor(char ch) {
            if (ch >= ASCII_START && ch <= ASCII_END) {
                return ascii[ch - ASCII_START];
            }
            synchronized (extra) {
                int[] cached = extra.get(ch);
                if (cached != null) return cached;
                BufferedImage scratch = new BufferedImage(sw, sh, BufferedImage.TYPE_INT_ARGB);
                Graphics2D g2 = scratch.createGraphics();
                int[] mask;
                try {
                    configureGraphics(g2);
                    mask = rasterizeChar(scratch, g2, ch);
                } finally {
                    g2.dispose();
                }
                extra.put(ch, mask);
                return mask;
            }
        }

        private void configureGraphics(Graphics2D g2) {
            g2.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING, RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
            g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
            g2.setRenderingHint(RenderingHints.KEY_FRACTIONALMETRICS, RenderingHints.VALUE_FRACTIONALMETRICS_ON);
            g2.setFont(sampleFont);
        }

        private int[] rasterizeChar(BufferedImage scratch, Graphics2D g2, char ch) {
            int[] buf = ((DataBufferInt) scratch.getRaster().getDataBuffer()).getData();
            Arrays.fill(buf, 0xff000000);

            String s = String.valueOf(ch);
            FontMetrics fm = g2.getFontMetrics();
            int charW = fm.charWidth(ch);
            int x = Math.round((sw - charW) / 2.0f);
            int baseline = Math.round((sh - (fm.getAscent() + fm.getDescent())) / 2.0f + fm.getAscent());

            g2.setColor(Color.WHITE);
            g2.drawString(s, x, baseline);

            int[] mask = new int[gw * gh];
            int blockArea = sampleScale * sampleScale;
            int peak = 0;
            boolean anyInk = false;

            for (int cy = 0; cy < gh; cy++) {
                int y0 = cy * sampleScale;
                for (int cx = 0; cx < gw; cx++) {
                    int x0 = cx * sampleScale;
                    int sum = 0;
                    for (int dy = 0; dy < sampleScale; dy++) {
                        int row = (y0 + dy) * sw + x0;
                        for (int dx = 0; dx < sampleScale; dx++) {
                            int v = buf[row + dx] & 0xff;
                            sum += v;
                            if (v > 12) anyInk = true;
                        }
                    }
                    double avg = (double) sum / (blockArea * 255.0);
                    double boosted = Math.min(1.0, Math.pow(avg * 2.35, 0.76));
                    int alpha = (int) Math.round(boosted * 232.0);
                    mask[cy * gw + cx] = alpha;
                    if (alpha > peak) peak = alpha;
                }
            }

            // Guarantee delicate characters (., ,, -, ', `) remain crisp and legible.
            if (anyInk && peak > 0 && peak < 110) {
                double lift = 115.0 / peak;
                for (int i = 0; i < mask.length; i++) {
                    mask[i] = Math.min(232, (int) Math.round(mask[i] * lift));
                }
            } else if (!anyInk && !Character.isWhitespace(ch)) {
                // Fallback for characters missing from the monospace font.
                int midRow = Math.max(0, gh - 1);
                for (int cx = 0; cx < gw; cx++) {
                    mask[midRow * gw + cx] = 145;
                }
            }
            return mask;
        }
    }
}
