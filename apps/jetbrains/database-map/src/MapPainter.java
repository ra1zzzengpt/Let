package dev.let.dbmap;

import java.awt.*;
import java.awt.geom.*;
import java.awt.image.BufferedImage;
import java.util.*;
import static dev.let.dbmap.Diagram.*;

final class MapPainter {
    private static final Font TITLE = new Font(Font.DIALOG, Font.BOLD, 17);
    private static final Font SMALL = new Font(Font.DIALOG, Font.PLAIN, 12);
    private static final Font NAME = new Font(Font.MONOSPACED, Font.PLAIN, 14);
    private static final Font TYPE = NAME.deriveFont(12f);
    private static final Font BADGE = NAME.deriveFont(Font.BOLD, 11f);
    private final Color background, grid, face, line, text, muted, header, ink, wire, highlight;

    MapPainter(boolean light) {
        background = gray(light ? 248 : 15); grid = gray(light ? 215 : 40);
        face = gray(light ? 255 : 28); line = gray(light ? 196 : 62);
        text = gray(light ? 24 : 240); muted = gray(light ? 93 : 172);
        header = gray(light ? 33 : 232); ink = gray(light ? 250 : 21);
        wire = gray(light ? 93 : 159); highlight = gray(light ? 228 : 56);
    }
    private static Color gray(int n) { return new Color(n, n, n); }

    void background(Graphics2D g, int w, int h, double dx, double dy, double zoom) {
        g.setColor(background); g.fillRect(0, 0, w, h);
        g.setColor(grid);
        double step = zoom * 24;
        while (step < 16) step *= 2;
        for (double y = dy % step; y < h; y += step)
            for (double x = dx % step; x < w; x += step) g.fillRect((int)x, (int)y, 2, 2);
    }

    void draw(Graphics2D g, Diagram map, Card focus, int row, double zoom, boolean export) {
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
        g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING, RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
        g.setRenderingHint(RenderingHints.KEY_FRACTIONALMETRICS, RenderingHints.VALUE_FRACTIONALMETRICS_ON);
        boolean overview = !export && zoom < .40;
        var ports = new HashSet<Port>();
        var connected = new HashSet<Card>();
        var active = new ArrayList<Wire>();
        var faded = AlphaComposite.SrcOver.derive(.32f);
        var normal = g.getComposite();
        if (focus != null) g.setComposite(faded);
        for (var edge : map.wires) {
            if (edge.touches(focus) && (row < 0 || touches(edge.from(), focus, row) || touches(edge.to(), focus, row))) {
                active.add(edge);
                ports.add(edge.from()); ports.add(edge.to());
                connected.add(edge.from().card()); connected.add(edge.to().card());
            } else drawWire(g, map.route(edge), false, zoom);
        }
        g.setComposite(normal);
        for (var edge : active) drawWire(g, map.route(edge), true, zoom);
        for (var c : map.cards) {
            if (!g.hitClip((int)c.x - 6, (int)c.y - 6, WIDTH + 12, c.height + 16)) continue;
            if (focus != null && !connected.contains(c) && focus != c) g.setComposite(faded);
            drawCard(g, c, focus == c, row, ports, overview);
            g.setComposite(normal);
        }
    }

    private static boolean touches(Port port, Card card, int row) {
        return port.card() == card && port.index() == row;
    }

    private void drawWire(Graphics2D g, Route path, boolean active, double zoom) {
        float stroke = (float)Math.max(active ? 2.6 : 1.65, (active ? 1.8 : 1) / zoom);
        g.setColor(active ? text : wire);
        g.setStroke(new BasicStroke(stroke, BasicStroke.CAP_ROUND, BasicStroke.JOIN_ROUND));
        g.draw(path.path());
        double x = path.x1(), y = path.y1();
        var dot = new Ellipse2D.Double(x - 4, y - 4, 8, 8);
        g.setColor(background); g.fill(dot);
        g.setColor(active ? text : wire); g.draw(dot);
        x = path.x2(); y = path.y2();
        var arrow = new Path2D.Double();
        arrow.moveTo(x, y); arrow.lineTo(x - 10 * path.direction(), y - 5);
        arrow.lineTo(x - 10 * path.direction(), y + 5); arrow.closePath();
        g.fill(arrow);
    }

    private void drawCard(Graphics2D parent, Card c, boolean focus, int row, Set<Port> ports, boolean overview) {
        var g = (Graphics2D)parent.create();
        g.translate(c.x, c.y);
        var shape = new RoundRectangle2D.Double(0, 0, WIDTH, c.height, 22, 22);
        g.setColor(new Color(0, 0, 0, 30)); g.fillRoundRect(0, 5, WIDTH, c.height, 22, 22);
        g.setColor(face); g.fill(shape);
        g.setColor(focus ? text : line); g.setStroke(new BasicStroke(focus ? 2.6f : 1.2f)); g.draw(shape);
        g.clip(shape);
        g.setColor(header); g.fillRect(0, 0, WIDTH, HEADER);
        g.setColor(ink);
        g.setStroke(new BasicStroke(1.7f));
        g.drawRoundRect(17, 21, 21, 19, 4, 4);
        g.drawLine(18, 27, 37, 27); g.drawLine(24, 28, 24, 39); g.drawLine(18, 33, 37, 33);
        var table = c.table;
        if (overview) {
            label(g, TITLE.deriveFont(26f), table.id().name(), 50, 40, WIDTH - 64, false);
        } else {
            label(g, TITLE, table.id().name(), 51, 27, WIDTH - 110, false);
            label(g, SMALL, table.id().scope().toString(), 52, 46, WIDTH - 112, false);
            String count = Integer.toString(table.columns().size());
            g.setFont(BADGE);
            int w = Math.max(26, g.getFontMetrics().stringWidth(count) + 12);
            g.fillRoundRect(WIDTH - 15 - w, 20, w, 22, 12, 12);
            g.setColor(header); g.drawString(count, WIDTH - 15 - (w + g.getFontMetrics().stringWidth(count))/2, 35);
        }
        if (table.columns().isEmpty()) {
            g.setColor(muted); g.setFont(SMALL); g.drawString("No columns loaded", 16, HEADER + 25);
        }
        Rectangle clip = g.getClipBounds();
        int first = Math.max(0, (clip.y - HEADER - 6) / ROW);
        for (int i = first; i < table.columns().size() && HEADER + 6 + ROW*i < clip.getMaxY(); i++) {
            var col = table.columns().get(i);
            int y = HEADER + 6 + ROW*i;
            if (focus && row == i || ports.contains(new Port(c, i))) {
                g.setColor(highlight); g.fillRoundRect(6, y, WIDTH - 12, ROW, 9, 9);
            }
            String key = col.primary() ? col.foreign() ? "PK/FK" : "PK" : col.foreign() ? "FK" : "";
            int w = key.length() > 2 ? 40 : 25;
            if (!key.isEmpty()) {
                g.setColor(col.primary() ? text : line);
                g.fillRoundRect(14, y+5, w, 19, 7, 7);
                g.setColor(col.primary() ? face : text);
                g.setFont(BADGE); g.drawString(key, 14 + (w - g.getFontMetrics().stringWidth(key))/2, y + 18);
            } else {
                g.setColor(muted); g.setStroke(new BasicStroke(1.2f));
                if (col.required()) g.fillOval(23, y + 11, 6, 6); else g.drawOval(23, y + 11, 6, 6);
            }
            if (overview) {
                g.setColor(line); g.fillRoundRect(54, y+11, 38 + Math.min(120, col.name().length()*7), 7, 6, 6);
            } else {
                int left = w + 24;
                g.setColor(muted);
                int right = label(g, TYPE, col.type(), WIDTH-15, y+19, 106, true);
                g.setColor(text); label(g, NAME, col.name(), left, y+19, right - left - 12, false);
            }
        }
        g.dispose();
    }

    private static int label(Graphics2D g, Font font, String value, int x, int y, int width, boolean right) {
        g.setFont(font);
        var fm = g.getFontMetrics();
        if (fm.stringWidth(value) > width) {
            int lo = 0, hi = value.length();
            while (lo < hi) {
                int n = (lo + hi + 1) / 2;
                if (fm.stringWidth(value.substring(0, n) + "…") <= width) lo = n; else hi = n - 1;
            }
            value = value.substring(0, lo) + "…";
        }
        if (right) x -= fm.stringWidth(value);
        g.drawString(value, x, y);
        return x;
    }

    BufferedImage image(Diagram map) {
        var box = map.bounds();
        double scale = Math.min(2, 4096 / Math.max(box.width, box.height));
        var image = new BufferedImage((int)Math.ceil(box.width*scale), (int)Math.ceil(box.height*scale), BufferedImage.TYPE_INT_RGB);
        var g = image.createGraphics();
        try {
            background(g, image.getWidth(), image.getHeight(), -box.x*scale, -box.y*scale, scale);
            g.scale(scale, scale); g.translate(-box.x, -box.y);
            draw(g, map, null, -1, scale, true);
        } finally { g.dispose(); }
        return image;
    }
}
