package dev.let.replay;

import java.awt.*;
import java.awt.geom.Ellipse2D;
import java.awt.image.BufferedImage;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.regex.Pattern;

/** A deterministic timeline shared by the preview, the video encoder and the demo. */
public final class TypingMovie {
    public static final int FPS = 30, MAX_CHARS = 10000, MAX_SPEED = 1000;
    public static final List<Integer> SPEEDS = List.of(5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 75,
            90, 100, 120, 150, 180, 200, 250, 300, 400, 500, 750, MAX_SPEED);
    private static final double PROJECT_INTRO = .36, PROJECT_HOLD = .44;
    private static final int COLUMNS = 72, LINE = 31;
    private static final Font MONO = mono();
    private static final Font UI = new Font(Font.SANS_SERIF, Font.PLAIN, 18);
    private static final Color PANEL = new Color(0x151619), INK = new Color(0xe5e6ed);
    private static final Color[] SYNTAX = {INK, new Color(0x9198a3), new Color(0xb9dfab),
            new Color(0xefbb8a), new Color(0xccb4f1), new Color(0x9ecffa), new Color(0x89d7c8)};
    private static final Pattern TOKENS = Pattern.compile(
            "(//.*|#.*)|(?:\"(?:\\\\.|[^\"\\\\])*+\"|'(?:\\\\.|[^'\\\\])*+'|`[^`]*`)|" +
            "\\b(?:0x[0-9a-fA-F]+|[0-9]+(?:\\.[0-9]+)?)\\b|[\\p{L}_$][\\p{L}\\p{N}_$]*");
    private static final Pattern KEYWORDS = Pattern.compile(
            "abstract|as|async|await|break|case|catch|class|const|continue|def|do|else|enum|export|extends|" +
            "false|final|fn|for|from|fun|func|function|if|impl|import|in|int|interface|let|match|mut|new|" +
            "null|None|of|package|private|protected|pub|public|return|self|static|struct|switch|this|throw|" +
            "true|True|False|try|type|use|val|var|void|while|with|yield");

    public enum Style {
        Graphite(0x63656b, 0x202126, 0xe6e6e9), Sage(0x5d7968, 0x172b28, 0xbce7c4),
        Lavender(0x8271ab, 0x27213c, 0xd5bfff), Ember(0x9e614c, 0x331e24, 0xffc49b);
        final Color light, dark, accent;
        Style(int light, int dark, int accent) {
            this.light = new Color(light); this.dark = new Color(dark); this.accent = new Color(accent);
        }
    }
    public record Scene(String title, String subtitle, String code) {}
    private record Row(int line, int start, int end, double at) {}


    private static Font mono() {
        Font font = new Font("JetBrains Mono", Font.PLAIN, 22);
        return font.getFamily().equals("Dialog") ? new Font(Font.MONOSPACED, Font.PLAIN, 22) : font;
    }

    private static int[] colors(String line) {
        int[] colors = new int[line.length()];
        var tokens = TOKENS.matcher(line);
        while (tokens.find()) {
            String token = tokens.group();
            char first = token.charAt(0);
            int color = tokens.group(1) != null ? 1 : "\"'`".indexOf(first) >= 0 ? 2 :
                    Character.isDigit(first) ? 3 : KEYWORDS.matcher(token).matches() ? 4 :
                    tokens.end() < line.length() && line.charAt(tokens.end()) == '(' ? 5 :
                    Character.isUpperCase(first) ? 6 : 0;
            Arrays.fill(colors, tokens.start(), tokens.end(), color);
        }
        return colors;
    }

    private static final class Take {
        final Scene scene;
        final List<Row> rows = new ArrayList<>();
        final int[] glyphs;
        final byte[] tint;
        final double[] times;
        final double duration;
        int length;

        Take(Scene scene, int speed, boolean project) {
            this.scene = scene;
            String text = scene.code.stripTrailing().replace("\r", "");
            // Avoid boxed timestamps and per-character objects for large files.
            int capacity = text.length();
            for (int i = 0; i < text.length(); i++) if (text.charAt(i) == '\t') capacity += 3;
            glyphs = new int[capacity];
            tint = new byte[capacity];
            times = new double[capacity];
            double t = project ? PROJECT_INTRO : .48;
            int number = 0;
            for (String line : text.split("\n", -1)) {
                int[] color = colors(line);
                int start = length;
                double at = t;
                boolean first = true;
                number++;
                for (int i = 0; i < line.length();) {
                    int cp = line.codePointAt(i);
                    int columns = cp == '\t' ? 4 - (length - start) % 4 : 1;
                    if (project) t += 1.0 / MAX_SPEED;
                    for (int j = 0; j < columns; j++) {
                        if (length - start == COLUMNS) {
                            rows.add(new Row(first ? number : 0, start, length, at));
                            first = false;
                            start = length; at = t;
                        }
                        if (!project) t += (Character.isWhitespace(cp) ? .36 : 1 + .14 * Math.sin(i * 3.17)) / speed;
                        glyphs[length] = cp == '\t' ? ' ' : cp;
                        tint[length] = (byte) color[i];
                        times[length++] = t;
                    }
                    if (!project && ",;:{}".indexOf(cp) >= 0) t += 2.4 / speed;
                    i += Character.charCount(cp);
                }
                rows.add(new Row(first ? number : 0, start, length, at));
                t += project ? 1.0 / MAX_SPEED : Math.min(.25, 4.0 / speed);
            }
            duration = project ? projectDuration(text) : t + 1.25;
        }

        int visible(double t) {
            int low = 0, high = length;
            while (low < high) {
                int mid = (low + high) >>> 1;
                if (times[mid] <= t) low = mid + 1;
                else high = mid;
            }
            return low;
        }

        int row(double t) {
            int low = 0, high = rows.size();
            while (low + 1 < high) {
                int mid = (low + high) >>> 1;
                if (rows.get(mid).at <= t) low = mid;
                else high = mid;
            }
            return low;
        }
    }

    private static double projectDuration(String code) {
        return PROJECT_INTRO + code.codePointCount(0, code.length()) / (double) MAX_SPEED + PROJECT_HOLD;
    }

    private final List<Scene> scenes;
    private final List<Take> takes = new ArrayList<>();
    private final double[] starts;
    private final Style style;
    private final double duration;
    private final boolean project;
    private volatile Take cached;

    public TypingMovie(List<Scene> scenes, int speed, Style style) {
        this(scenes, speed, style, false);
    }

    // No speed argument: the project timeline is always played at the maximum rate.
    public static TypingMovie project(List<Scene> files, Style style) {
        return new TypingMovie(files, MAX_SPEED, style, true);
    }

    private TypingMovie(List<Scene> input, int speed, Style style, boolean project) {
        if (speed < 1 || speed > MAX_SPEED) throw new IllegalArgumentException("Invalid typing speed.");
        this.style = style;
        this.project = project;
        if (!project && input.stream().mapToLong(s -> s.code.length()).sum() > MAX_CHARS)
            throw new IllegalArgumentException("Select at most 10,000 characters or fewer commits.");
        scenes = input.stream().filter(s -> !s.code.isBlank()).toList();
        if (scenes.isEmpty()) throw new IllegalArgumentException("No code to animate.");
        starts = new double[scenes.size()];
        double elapsed = 0;
        for (int i = 0; i < scenes.size(); i++) {
            Scene scene = scenes.get(i);
            starts[i] = elapsed;
            if (project) {
                elapsed += projectDuration(scene.code.stripTrailing().replace("\r", ""));
            } else {
                Take take = new Take(scene, speed, false);
                elapsed += take.duration;
                takes.add(take);
            }
        }
        duration = elapsed;
    }

    public int sceneIndex(int frame) {
        int i = Arrays.binarySearch(starts, Math.max(0, frame) / (double) FPS);
        return i < 0 ? -i - 2 : i;
    }
    public int sceneFrame(int index) {
        return (int) Math.ceil((starts[index] + PROJECT_INTRO) * FPS);
    }
    private Take take(int index) {
        if (!project) return takes.get(index);
        // Seek without allocating syntax/highlighting buffers for the entire project.
        Scene scene = scenes.get(index);
        Take active = cached;
        if (active == null || active.scene != scene) cached = active = new Take(scene, MAX_SPEED, true);
        return active;
    }
    public int frames() { return (int) Math.ceil(duration * FPS); }
    public double seconds() { return duration; }
    private static double ease(double x) {
        x = Math.max(0, Math.min(1, x));
        return x * x * (3 - 2 * x);
    }
    private static String shorten(String text, int length) {
        return text.codePointCount(0, text.length()) <= length ? text : text.substring(0, text.offsetByCodePoints(0, length)) + "…";
    }

    public void paint(BufferedImage image, int frame) {
        double now = Math.max(0, Math.min(duration, frame / (double) FPS));
        int index = sceneIndex(frame);
        double t = now - starts[index];
        Take take = take(index);
        Graphics2D g = image.createGraphics();
        try {
            g.scale(image.getWidth() / 1280.0, image.getHeight() / 720.0);
            g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
            g.setRenderingHint(RenderingHints.KEY_FRACTIONALMETRICS, RenderingHints.VALUE_FRACTIONALMETRICS_ON);
            g.setPaint(new GradientPaint(0, 0, style.light, 1160, 720, style.dark));
            g.fillRect(0, 0, 1280, 720);
            g.setColor(new Color(255, 255, 255, 24));
            for (int r = 130; r < 600; r += 44) {
                double offset = 30 * Math.sin(now * .32);
                g.draw(new Ellipse2D.Double(1230 + offset - r, 30 - r, 2 * r, 2 * r));
                g.draw(new Ellipse2D.Double(-offset - r, 720 - r, 2 * r, 2 * r));
            }
            double entry = ease(t / .34);
            double fade = index == scenes.size() - 1 ? 1 : ease((take.duration - t) / .22);
            g.translate(0, 22 * (1 - entry) - 12 * (1 - fade));
            g.setComposite(AlphaComposite.SrcOver.derive((float) (entry * fade)));
            for (int i = 0; i < 10; i++) {
                g.setColor(new Color(0, 0, 0, 8));
                g.fillRoundRect(80 - i * 2, 74 - i, 1120 + i * 4, 600 + i * 3, 60, 60);
            }
            g.setColor(PANEL);
            g.fillRoundRect(80, 60, 1120, 600, 46, 46);
            g.setColor(new Color(0x37383d));
            g.drawLine(80, 128, 1199, 128);
            g.drawLine(80, 607, 1199, 607);
            for (int i = 0; i < 3; i++) {
                g.setColor(new Color(255, 255, 255, 75 + i * 55));
                g.fillOval(111 + i * 21, 88, 12, 12);
            }
            g.setColor(INK);
            g.setFont(UI.deriveFont(Font.BOLD));
            String label = shorten(take.scene.title, 52);
            g.drawString(label, 640 - g.getFontMetrics().stringWidth(label) / 2, 101);
            g.setColor(style.accent);
            g.setFont(MONO.deriveFont(16f));
            g.drawString("● REC", 1110, 100);
            g.setColor(new Color(0xb6b8bf));
            g.setFont(UI.deriveFont(16f));
            g.drawString(shorten(take.scene.subtitle, 60), 112, 640);
            g.setFont(MONO.deriveFont(16f));
            String counter = (index + 1) + " / " + scenes.size();
            g.drawString(counter, 865 - g.getFontMetrics().stringWidth(counter), 640);
            g.setColor(new Color(0x3c3e45));
            g.fillRoundRect(892, 632, 274, 5, 5, 5);
            g.setColor(style.accent);
            g.fillRoundRect(892, 632, (int) Math.round(274 * now / duration), 5, 5, 5);
            drawCode(g, take, t);
        } finally { g.dispose(); }
    }

    private void drawCode(Graphics2D g, Take take, double t) {
        int line = take.row(t);
        int shown = take.visible(t);
        // Limit easing lag to one row so the caret stays on screen at 1,000 chars/s.
        double scroll = Math.max(0, line - 13);
        for (int i = Math.max(12, line - 1); i <= line; i++)
            scroll += ease((t - take.rows.get(i).at) / .18);
        g.clipRect(90, 139, 1100, 458);
        g.translate(0, -scroll * LINE);
        g.setColor(new Color(255, 255, 255, 9));
        g.fillRoundRect(98, 149 + line * LINE, 1084, LINE, 10, 10);
        g.setFont(MONO);
        double cell = MONO.getStringBounds("M", g.getFontRenderContext()).getWidth();
        for (int i = (int) scroll; i <= line; i++) {
            Row row = take.rows.get(i);
            int y = 172 + i * LINE;
            if (row.line != 0) {
                g.setFont(MONO.deriveFont(16f));
                g.setColor(i == line ? style.accent : new Color(0x727681));
                String number = Integer.toString(row.line);
                g.drawString(number, 151 - g.getFontMetrics().stringWidth(number), y - 2);
                g.setFont(MONO);
            }
            int stop = Math.min(row.end, shown);
            for (int j = row.start; j < stop; j++) {
                if (take.glyphs[j] == ' ') continue;
                g.setColor(SYNTAX[take.tint[j]]);
                g.drawString(Character.toString(take.glyphs[j]), (float) (179 + (j - row.start) * cell), y);
            }
            if (i == line && (shown < take.length || Math.sin(t * 8) > -.2)) {
                g.setColor(style.accent);
                g.fillRoundRect((int) Math.round(179 + (stop - row.start) * cell), y - 21, 3, 26, 3, 3);
            }
        }
    }
}
