package dev.let.map;

import dev.let.shared.Sources;
import java.awt.*;
import java.awt.geom.*;
import java.awt.image.BufferedImage;
import java.util.*;
import java.util.List;


/** A stable spiral of files ordered by path. Links are hints, not a compiler graph. */
public final class Atlas {
    public static final int WIDTH = 1200, HEIGHT = 760, LIMIT = 6000, LINK_LIMIT = 30000;
    static final int[] INK = {0xb9a6ff, 0x8ae2cc, 0xffbc93, 0x8fc8ff, 0xed9ebe, 0xf2df96, 0xa8bdc8};
    private static final String[] GROUPS = {"JVM", "Python", "Rust", "C/C++", "Web", "JS/TS", "Other"};
    public record Dot(String path, String name, int lines, int group, double x, double y, double radius) {}
    public record Link(int a, int b) {}
    public final List<Dot> dots = new ArrayList<>();
    public final Set<Link> links = new LinkedHashSet<>();
    public final String title;
    final List<Set<Integer>> adjacent = new ArrayList<>();
    final Forces layout;
    private final int total;
    private final int[] counts = new int[GROUPS.length];

    private static int group(String ext) {
        return switch (ext) {
            case "java", "kt", "kts", "scala", "groovy" -> 0;
            case "py", "pyi" -> 1;
            case "rs" -> 2;
            case "c", "cpp", "cc", "cxx", "h", "hpp", "hxx" -> 3;
            case "html", "css", "scss", "vue", "svelte" -> 4;
            case "js", "jsx", "ts", "tsx", "mjs" -> 5;
            default -> 6;
        };
    }
    public Atlas(String title, List<Sources.File> files, Runnable check) {
        this(title, new Index(files.stream().limit(LIMIT).map(Index::describe).toList()), check);
    }
    Atlas(String title, Index index, Runnable check) {
        this.title = title;
        int n = index.files.size(); total = n + index.skipped;
        for (int i = 0; i < n; i++) {
            check.run();
            var file = index.files.get(i);
            adjacent.add(new HashSet<>());
            int lines = file.lines();
            int group = group(file.name().substring(file.name().lastIndexOf('.') + 1).toLowerCase(Locale.ROOT));
            counts[group]++;
            double angle = 2.39996323 * i, distance = Math.sqrt((double)i / n);
            double size = Math.min(185 / Math.sqrt(n), 23) * (.26 + Math.min(.74, Math.sqrt(lines) / 36));
            dots.add(new Dot(file.path(), file.name(), lines, group, 575 + 483 * distance * Math.cos(angle),
                    377 + 255 * distance * Math.sin(angle), size));
        }
        for (int i=0; i<n && links.size()<LINK_LIMIT; i++) {
            check.run();
            var file = index.files.get(i);
            for (String key : file.hints()) {
                int j = index.resolve(file.path(),key);
                if (j<0 || j==i) continue;
                links.add(new Link(Math.min(i,j), Math.max(i,j)));
                adjacent.get(i).add(j); adjacent.get(j).add(i);
                if (links.size()>=LINK_LIMIT) break;
            }
        }
        layout = new Forces(this);
        for (int step=0;step<80;step++) { check.run(); layout.step(-1); }
    }
    public BitSet neighbours(int start, int depth) {
        var result = new BitSet(dots.size()); result.set(start);
        var next = new ArrayDeque<Integer>(); next.add(start);
        for (int d=0; d<depth; d++) {
            for (int i=next.size(); i>0; i--) {
                for (int other : adjacent.get(next.remove())) {
                    if (!result.get(other)) { result.set(other); next.add(other); }
                }
            }
        }
        return result;
    }
    String summary() {
        int skipped = total - dots.size();
        return layout.visible.cardinality() + " / " + dots.size() + " files  ·  " + links.size() + " links" +
                (links.size()==LINK_LIMIT ? " (limit)" : "") + (skipped==0 ? "" : "  ·  " + skipped + " skipped");
    }
    public int hit(double x, double y) {
        int nearest = -1;
        double best = Double.MAX_VALUE;
        for (int i = 0; i < dots.size(); i++) {
            Dot d = dots.get(i);
            double distance = Point2D.distance(x, y, d.x, d.y);
            if (distance < best && distance <= d.radius + 5) { nearest = i; best = distance; }
        }
        return nearest;
    }
    private static String clip(String s, int length) { return s.length() > length ? s.substring(0, length-1) + "…" : s; }
    public void draw(Graphics2D g, int focus, String search) {
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
        g.setColor(new Color(0x111219)); g.fillRect(0, 0, WIDTH, HEIGHT);
        g.setColor(new Color(0x282934));
        for (int y = 108; y < 660; y += 20)
            for (int x = 40; x < 1170; x += 20) g.fillRect(x, y, 2, 2);
        for (int r : new int[]{160, 320, 480}) g.drawOval(575-r, 377-r/2, r*2, r);
        g.setFont(new Font("SansSerif", Font.BOLD, 32));
        g.setColor(Color.WHITE); g.drawString(clip(title, 25), 44, 64);
        g.setFont(new Font("Monospaced", Font.PLAIN, 17));
        g.setColor(new Color(INK[0]));
        g.drawString(dots.size() + (dots.size() == total ? "" : " / " + total) + " FILES    " + links.size() + " LINKS    /    LET MAP", 682, 61);
        Set<Integer> nearby = new HashSet<>();
        for (Link link : links) {
            Dot a = dots.get(link.a), b = dots.get(link.b);
            boolean lit = link.a == focus || link.b == focus;
            if (lit) { nearby.add(link.a); nearby.add(link.b); }
            g.setColor(new Color(199, 204, 246, lit ? 235 : focus >= 0 ? 16 : 78));
            g.draw(new Line2D.Double(a.x, a.y, b.x, b.y));
        }
        for (int i = 0; i < dots.size(); i++) {
            Dot d = dots.get(i);
            boolean hit = !search.isEmpty() && d.path.toLowerCase(Locale.ROOT).contains(search);
            boolean dim = i != focus && !hit && (!search.isEmpty() || focus >= 0 && !nearby.contains(i));
            double r = d.radius;
            g.setColor(dim ? new Color(0x444452) : new Color(INK[d.group]));
            g.fill(new Ellipse2D.Double(d.x-r, d.y-r, 2*r, 2*r));
            if (hit || i == focus) g.draw(new Ellipse2D.Double(d.x-r-4, d.y-r-4, 2*r+8, 2*r+8));
            if (i == focus || (dots.size() <= 24 && !dim)) {
                g.setFont(new Font("Monospaced", Font.PLAIN, 14));
                g.drawString(clip(d.name, 18), (float)d.x+9, (float)(d.y-r-5));
            }
        }
        int x = 44;
        g.setFont(new Font("SansSerif", Font.BOLD, 17));
        for (int i = 0; i < counts.length; i++) if (counts[i] != 0) {
            g.setColor(new Color(INK[i])); g.fillOval(x, 697, 13, 13);
            g.drawString(GROUPS[i] + "  " + counts[i], x+23, 710); x += 160;
        }
    }
    public BufferedImage image() {
        var image = new BufferedImage(WIDTH*2, HEIGHT*2, BufferedImage.TYPE_INT_RGB);
        Graphics2D g = image.createGraphics();
        try { g.scale(2, 2); draw(g, -1, ""); } finally { g.dispose(); }
        return image;
    }
}
