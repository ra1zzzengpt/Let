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
    public static final int FPS = 30, MAX_CHARS = 10000, MAX_SPEED = 5000;
    public static final List<Integer> SPEEDS = List.of(5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 75,
            90, 100, 120, 150, 180, 200, 250, 300, 400, 500, 750, 1000, 3000, MAX_SPEED);
    public static final List<Integer> PROJECT_SPEEDS = List.of(1000, 3000, MAX_SPEED);
    public static final List<Integer> SWITCH_MS = List.of(0, 50, 100, 200, 400, 800, 1200, 2000);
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
    /** Each changed line includes a trailing newline; an empty string means no lines. */
    public record Edit(int number, List<String> before, String removed, String added, List<String> after) {}
    public record Scene(String title, String subtitle, String code, List<Edit> edits) {
        public Scene(String title, String subtitle, String code) { this(title, subtitle, code, List.of()); }
        public boolean hasContent() { return !edits.isEmpty() || !code.isBlank(); }
    }

    // Keep a minimum of three frames per operation, even at 5,000 characters/s.
    public record Step(Edit edit, boolean deleting, double start, double span, double hold) {
        String code() { return deleting ? edit.removed : edit.added; }
        public double fraction(double t) {
            double fraction = Math.clamp((t - start) / span, 0, 1);
            return deleting ? 1 - fraction : fraction;
        }
        double end() { return start + span + hold; }
    }
    private static List<Step> sequence(Scene scene, int speed) {
        var steps = new ArrayList<Step>();
        double t = 0;
        for (Edit edit : scene.edits) {
            for (boolean deleting : new boolean[]{true, false}) {
                String code = deleting ? edit.removed : edit.added;
                if (code.isEmpty()) continue;
                double seconds = code.codePointCount(0, code.length()) / (double) speed;
                Step step = new Step(edit, deleting, t + (deleting ? .12 : 0), Math.max(.1, seconds), deleting ? .07 : .12);
                steps.add(step);
                t = step.end();
            }
        }
        return steps;
    }
    private record Row(int line, int sourceLine, int start, int end, double at) {}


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

        Take(Scene scene, int speed, boolean uniform, boolean edit) {
            this.scene = scene;
            String text = edit ? scene.code.substring(0, scene.code.length() - 1) : scene.code.stripTrailing().replace("\r", "");
            // Avoid boxed timestamps and per-character objects for large files.
            int capacity = text.length();
            for (int i = 0; i < text.length(); i++) if (text.charAt(i) == '\t') capacity += 3;
            glyphs = new int[capacity];
            tint = new byte[capacity];
            times = new double[capacity];
            double t = uniform ? 0 : .48;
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
                    if (uniform) t += 1.0 / speed;
                    for (int j = 0; j < columns; j++) {
                        if (length - start == COLUMNS) {
                            rows.add(new Row(first ? number : 0, number, start, length, at));
                            first = false;
                            start = length; at = t;
                        }
                        if (!uniform) t += (Character.isWhitespace(cp) ? .36 : 1 + .14 * Math.sin(i * 3.17)) / speed;
                        glyphs[length] = cp == '\t' ? ' ' : cp;
                        tint[length] = (byte) color[i];
                        times[length++] = t;
                    }
                    if (!uniform && ",;:{}".indexOf(cp) >= 0) t += 2.4 / speed;
                    i += Character.charCount(cp);
                }
                rows.add(new Row(first ? number : 0, number, start, length, at));
                t += uniform ? 1.0 / speed : Math.min(.25, 4.0 / speed);
            }
            duration = uniform ? t : t + 1.25;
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

    private final List<Scene> scenes;
    private final List<Take> takes = new ArrayList<>();
    private final List<List<Step>> tracks = new ArrayList<>();
    private final double[] starts;
    private final Style style;
    private final double duration, intro, hold;
    private final int speed;
    private final boolean project, changes;
    private volatile Take cached;

    public TypingMovie(List<Scene> scenes, int speed, Style style) {
        this(scenes, speed, style, false, 800);
    }
    public static TypingMovie project(List<Scene> files, Style style) {
        return project(files, 1000, style, 800);
    }
    public static TypingMovie project(List<Scene> files, int speed, Style style, int switchMs) {
        if (!PROJECT_SPEEDS.contains(speed)) throw new IllegalArgumentException("Choose 1000, 3000 or 5000 chars/s.");
        return new TypingMovie(files, speed, style, true, switchMs);
    }
    public static TypingMovie changes(List<Scene> scenes, int speed, Style style, int switchMs) {
        if (scenes.stream().anyMatch(s -> s.edits.isEmpty())) throw new IllegalArgumentException("Expected patch scenes.");
        return new TypingMovie(scenes, speed, style, false, switchMs);
    }
    private TypingMovie(List<Scene> input, int speed, Style style, boolean project, int switchMs) {
        if (speed < 1 || speed > MAX_SPEED) throw new IllegalArgumentException("Invalid typing speed.");
        if (!SWITCH_MS.contains(switchMs)) throw new IllegalArgumentException("Invalid transition length.");
        this.style = style;
        this.speed = speed;
        this.project = project;
        scenes = input.stream().filter(Scene::hasContent).toList();
        if (scenes.isEmpty()) throw new IllegalArgumentException("No code to animate.");
        changes = !scenes.getFirst().edits.isEmpty();
        if (!project && !changes && input.stream().mapToLong(s -> s.code.length()).sum() > MAX_CHARS)
            throw new IllegalArgumentException("Select at most 10,000 characters.");
        intro = switchMs * .00045;
        hold = switchMs * .00055;
        starts = new double[scenes.size()];
        double elapsed = 0;
        for (int i = 0; i < scenes.size(); i++) {
            Scene scene = scenes.get(i);
            starts[i] = elapsed;
            if (project || changes) {
                double body;
                if (changes) {
                    List<Step> steps = sequence(scene, speed);
                    tracks.add(steps);
                    body = steps.getLast().end();
                } else {
                    String code = scene.code.stripTrailing().replace("\r", "");
                    body = code.codePointCount(0, code.length()) / (double) speed;
                }
                // Align cuts to frames. A one-character file must not disappear at high speed.
                elapsed = (Math.round(elapsed * FPS) + Math.max(1, Math.ceil((intro + body + hold) * FPS))) / FPS;
            } else {
                Take take = new Take(scene, speed, false, false);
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
        return (int) Math.round((starts[index] + intro) * FPS);
    }
    private Take take(int index, Step step) {
        if (!project && !changes) return takes.get(index);
        Scene scene = scenes.get(index);
        String code = step != null ? step.code() : scene.code;
        Take active = cached;
        if (active == null || active.scene.code != code) {
            active = new Take(step == null ? scene : new Scene(scene.title, scene.subtitle, code), speed, true, step != null);
            cached = active;
        }
        return active;
    }
    public Step stepAt(int frame) {
        int index = sceneIndex(frame);
        var steps = tracks.get(index);
        double t = frame / (double) FPS - starts[index] - intro;
        int low = 0, high = steps.size() - 1;
        while (low < high) {
            int mid = (low + high) >>> 1;
            if (t >= steps.get(mid).end()) low = mid + 1;
            else high = mid;
        }
        return steps.get(low);
    }
    public int frames() { return (int) Math.ceil(duration * FPS - 1e-8); }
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
        Scene scene = scenes.get(index);
        Step step = changes ? stepAt(frame) : null;
        Take take = take(index, step);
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
            double end = index + 1 < scenes.size() ? starts[index + 1] : duration;
            double entry = project || changes ? (intro == 0 ? 1 : ease((t + .5 / FPS) / intro)) : ease(t / .34);
            double fade = index == scenes.size() - 1 || hold == 0 ? 1 : ease((end - now) / (hold * .5));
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
            String label = shorten(scene.title, 52);
            g.drawString(label, 640 - g.getFontMetrics().stringWidth(label) / 2, 101);
            g.setColor(style.accent);
            g.setFont(MONO.deriveFont(16f));
            if (step != null) g.setColor(new Color(step.deleting ? 0xffaaa5 : 0x9de3b4));
            g.drawString(step == null ? "● REC" : step.deleting ? "− DEL" : "+ ADD", 1110, 100);
            g.setColor(new Color(0xb6b8bf));
            g.setFont(UI.deriveFont(16f));
            g.drawString(shorten(scene.subtitle, 60), 112, 640);
            g.setFont(MONO.deriveFont(16f));
            String counter = (index + 1) + " / " + scenes.size();
            g.drawString(counter, 865 - g.getFontMetrics().stringWidth(counter), 640);
            g.setColor(new Color(0x3c3e45));
            g.fillRoundRect(892, 632, 274, 5, 5, 5);
            g.setColor(style.accent);
            g.fillRoundRect(892, 632, (int) Math.round(274 * now / duration), 5, 5, 5);
            double position = project ? t - intro + 1.0 / FPS : t;
            boolean gap = false;
            if (changes) {
                double fraction = step.fraction(t - intro);
                position = fraction * take.duration;
                gap = fraction <= 0;
            }
            drawCode(g, take, position, step, gap);
        } finally { g.dispose(); }
    }

    private void context(Graphics2D g, String text, int number, int row) {
        int y = 172 + row * LINE;
        g.setColor(new Color(0x727681));
        g.setFont(MONO.deriveFont(16f));
        String label = Integer.toString(number);
        g.drawString(label, 151 - g.getFontMetrics().stringWidth(label), y - 2);
        g.setFont(MONO);
        g.setColor(new Color(0xa6a7ad));
        g.drawString(shorten(text.replace("\t", "    "), COLUMNS), 179, y);
    }

    private void drawCode(Graphics2D g, Take take, double t, Step step, boolean gap) {
        int line = take.row(t);
        int shown = take.visible(t);
        Edit edit = step == null ? null : step.edit;
        int prefix = edit == null ? 0 : edit.before.size();
        int limit = 12 - prefix;
        // Bound scroll lag at high speeds; keep preceding context until it scrolls offscreen.
        double scroll = Math.max(0, line - limit - 1);
        for (int i = Math.max(limit, line - 1); i <= line; i++)
            scroll += ease((t - take.rows.get(i).at) / .18);
        g.clipRect(90, 139, 1100, 458);
        g.translate(0, (prefix - scroll) * LINE);
        Color accent = edit == null ? style.accent : new Color(step.deleting ? 0xffaaa5 : 0x9de3b4);
        if (edit != null) {
            for (int i = 0; i < prefix; i++) context(g, edit.before.get(i), edit.number - prefix + i, i - prefix);
            int next = gap ? 0 : line + 1;
            int nextNumber = edit.number + (gap ? 0 : take.rows.get(line).sourceLine);
            for (int i = 0; i < edit.after.size(); i++) context(g, edit.after.get(i), nextNumber + i, next + i);
            if (gap) return;
            g.setColor(step.deleting ? new Color(255, 95, 98, 30) : new Color(70, 221, 130, 26));
            g.fillRoundRect(98, 149, 1084, (line + 1) * LINE, 10, 10);
        }
        g.setColor(new Color(255, 255, 255, 9));
        g.fillRoundRect(98, 149 + line * LINE, 1084, LINE, 10, 10);
        g.setFont(MONO);
        double cell = MONO.getStringBounds("M", g.getFontRenderContext()).getWidth();
        for (int i = (int) scroll; i <= line; i++) {
            Row row = take.rows.get(i);
            int y = 172 + i * LINE;
            if (row.line != 0) {
                g.setFont(MONO.deriveFont(16f));
                if (edit != null) {
                    g.setColor(accent);
                    g.drawString(step.deleting ? "−" : "+", 105, y - 2);
                }
                g.setColor(i == line ? accent : new Color(0x727681));
                String number = Integer.toString(row.line + (edit == null ? 0 : edit.number - 1));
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
                g.setColor(accent);
                g.fillRoundRect((int) Math.round(179 + (stop - row.start) * cell), y - 21, 3, 26, 3, 3);
            }
        }
    }
}
