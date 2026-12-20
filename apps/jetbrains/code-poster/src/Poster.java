package dev.let.poster;

import dev.let.shared.Sources;
import java.awt.*;
import java.awt.image.BufferedImage;
import java.util.List;
import java.util.regex.Pattern;

/** Three columns of saved source excerpts, sampled across the project. */
public final class Poster {
    public enum Palette {
        Lavender(0x16141d, 0xc8afff, 0xffcdb6), Sage(0x101b18, 0x9fdfbb, 0xfbdba3),
        Paper(0xf6f2ea, 0x242633, 0x964a30);
        final Color paper, ink, accent;
        Palette(int paper, int ink, int accent) {
            this.paper = new Color(paper); this.ink = new Color(ink); this.accent = new Color(accent);
        }
    }
    private static final Pattern TOKEN = Pattern.compile("\\b(?:return|class|public|private|let|fn|def|fun|struct|if|for|while|import|from|void|int|var|const|new|static|use|true|false|self|function|package|async|await|[0-9]+)\\b");
    public static final int WIDTH = 2400, HEIGHT = 3200;
    private final List<Sources.File> files;
    private final String title;
    private final long lines;
    public Poster(String title, List<Sources.File> files) {
        this.title = title; this.files = files;
        lines = files.stream().mapToLong(f -> f.code().lines().count()).sum();
    }
    private static String crop(String line, int cap) {
        return line.length() > cap ? line.substring(0, cap-1) + "…" : line;
    }
    private static void excerpt(Graphics2D g, Palette colors, Sources.File file, int x, int y, int rows) {
        var old = g.getClip();
        g.clipRect(x, y-38, 695, (rows+2)*29);
        g.setColor(colors.accent);
        g.setFont(new Font("Monospaced", Font.BOLD, 25));
        g.drawString("/  " + crop(file.name(), 40), x, y);
        g.setFont(new Font("Monospaced", Font.PLAIN, 21));
        var iter = file.code().lines().iterator();
        y += 14;
        while (iter.hasNext() && rows > 0) {
            String line = crop(iter.next(), 120).replace("\t", "  ").stripTrailing();
            if (line.isBlank()) continue;
            rows--; y += 29;
            line = crop(line, 52);
            g.setColor(colors.ink); g.drawString(line, x, y);
            var m = TOKEN.matcher(line);
            g.setColor(colors.accent);
            while (m.find()) g.drawString(m.group(), x + g.getFontMetrics().stringWidth(line.substring(0,m.start())), y);
        }
        g.setClip(old);
    }
    public BufferedImage render(Palette colors, Runnable check) {
        var image = new BufferedImage(WIDTH, HEIGHT, BufferedImage.TYPE_INT_RGB);
        var g = image.createGraphics();
        try {
            g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
            g.setColor(colors.paper); g.fillRect(0, 0, WIDTH, HEIGHT);
            g.setColor(colors.ink); g.setFont(new Font("Monospaced", Font.BOLD, 32));
            g.drawString("LET   /   SOURCE COLLECTION                                      01    —    CODE POSTER", 110, 126);
            g.drawLine(110, 184, 2290, 184);
            var name = crop(title, 40);
            int size = 206;
            do { g.setFont(new Font("SansSerif", Font.BOLD, size)); size -= 4; }
            while (g.getFontMetrics().stringWidth(name) > 1790 && size > 32);
            g.drawString(name, 96, 438);
            g.setColor(colors.accent);
            for (int i=0; i<12; i++) {
                g.rotate(Math.PI/6, 2140, 356);
                g.fillRoundRect(2118, 214, 44, 110, 44, 44);
            }
            g.setFont(new Font("Monospaced", Font.PLAIN, 36));
            g.drawString(files.size() + " FILES     +     " + lines + " LINES", 114, 560);
            g.drawLine(110, 620, 2290, 620);
            int count = Math.min(12, files.size());
            int perColumn = (count+2)/3;
            int height = 2280 / perColumn;
            for (int i=0; i<count; i++) {
                check.run();
                int index = count == 1 ? 0 : i*(files.size()-1)/(count-1);
                excerpt(g, colors, files.get(index), 110+(i%3)*748, 734+(i/3)*height, height/29-3);
            }
            g.setColor(colors.ink); g.drawLine(110, 3010, 2290, 3010);
            g.setFont(new Font("Monospaced", Font.PLAIN, 29));
            g.drawString("SELECTED EXCERPTS    /    " + count + " SOURCES", 110, 3090);
            g.drawString("LET     ✦     " + colors.name().toUpperCase(java.util.Locale.ROOT), 1880, 3090);
        } finally { g.dispose(); }
        return image;
    }
}
