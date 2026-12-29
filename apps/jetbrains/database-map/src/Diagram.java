package dev.let.dbmap;

import java.awt.geom.*;
import java.util.*;
import static dev.let.dbmap.Schema.*;

/** World coordinates are shared by hit testing, the interactive view and the PNG. */
final class Diagram {
    static final int WIDTH = 314, HEADER = 62, ROW = 29, GAP = 104, PAD = 64;

    static final class Card {
        final Table table;
        final Set<Card> adjacent = new LinkedHashSet<>();
        final int height;
        double x, y;
        Card(Table table) {
            this.table = table;
            height = HEADER + Math.max(1, table.columns().size()) * ROW + 12;
        }
        boolean contains(double px, double py) {
            return px >= x && px <= x + WIDTH && py >= y && py <= y + height;
        }
        int row(double py) {
            int i = (int)Math.floor((py - y - HEADER - 6) / ROW);
            return i < 0 || i >= table.columns().size() ? -1 : i;
        }
        double center(int row) { return y + HEADER + 6 + (row + .5) * ROW; }
    }
    record Port(Card card, int index) {}
    record Wire(Port from, Port to, int lane) {
        boolean touches(Card card) { return from.card == card || to.card == card; }
    }
    final List<Card> cards = new ArrayList<>();
    final List<Wire> wires = new ArrayList<>();
    private final Map<Wire, Route> paths = new HashMap<>();
    private List<Card> topToBottom;

    // Copy positions and endpoints on the EDT. PNG rendering must not race a drag.
    Diagram(Diagram current) {
        var copies = new HashMap<Card, Card>();
        for (var c : current.cards) {
            var copy = new Card(c.table);
            copy.x = c.x; copy.y = c.y;
            copies.put(c, copy); cards.add(copy);
        }
        for (var edge : current.wires) {
            var from = new Port(copies.get(edge.from.card), edge.from.index);
            var to = new Port(copies.get(edge.to.card), edge.to.index);
            wires.add(new Wire(from, to, edge.lane));
        }
    }

    Diagram(Schema schema) {
        var ports = new HashMap<End, Port>();
        for (var table : schema.tables()) {
            var card = new Card(table);
            cards.add(card);
            for (int i = 0; i < table.columns().size(); i++) {
                ports.put(new End(table.id(), table.columns().get(i).name()), new Port(card, i));
            }
        }
        for (var link : schema.links()) {
            var from = ports.get(link.from());
            var to = ports.get(link.to());
            if (from.card != to.card) {
                from.card.adjacent.add(to.card);
                to.card.adjacent.add(from.card);
            }
            wires.add(new Wire(from, to, wires.size() % 5));
        }
        arrange();
    }

    // Place high-degree hubs first. Grow each component into neighbouring lanes,
    // balancing cumulative card height rather than the number of tables.
    void arrange() {
        paths.clear(); topToBottom = null;
        if (cards.isEmpty()) return;
        final int spacing = 52;
        int total = cards.stream().mapToInt(c -> c.height + spacing).sum();
        int count = Math.clamp(Math.round(Math.sqrt(total * 1.82 / (WIDTH + GAP))),
                Math.min(2, cards.size()), cards.size());
        int[] heights = new int[count];
        var order = Comparator.<Card>comparingInt(c -> -c.adjacent.size()).thenComparing(c -> c.table.id().toString());
        var placed = new HashMap<Card, Integer>();
        var queue = new ArrayDeque<Card>();
        int limit = total / count;
        for (var root : cards.stream().sorted(order).toList()) {
            if (placed.containsKey(root)) continue;
            queue.add(root);
            while (!queue.isEmpty()) {
                var card = queue.remove();
                if (placed.containsKey(card)) continue;
                int lane = 0;
                double best = Double.POSITIVE_INFINITY;
                for (int i = 0; i < count; i++) {
                    double cost = heights[i] + Math.abs(i - count / 2) * 2
                            + 3 * Math.max(0, heights[i] + card.height - limit);
                    for (var neighbour : card.adjacent) {
                        Integer previous = placed.get(neighbour);
                        if (previous != null) {
                            int distance = Math.abs(i - previous);
                            cost += (distance == 0 ? 1 : distance - 1) * 200;
                        }
                    }
                    if (cost < best) { best = cost; lane = i; }
                }
                card.x = lane * (WIDTH + GAP);
                card.y = heights[lane];
                heights[lane] += card.height + spacing;
                placed.put(card, lane);
                card.adjacent.stream().filter(c -> !placed.containsKey(c)).sorted(order).forEach(queue::add);
            }
        }
        int max = Arrays.stream(heights).max().orElseThrow();
        for (var card : cards) card.y += (max - heights[placed.get(card)]) / 2.0;
    }

    Rectangle2D.Double bounds() {
        var box = new Rectangle2D.Double();
        if (!cards.isEmpty()) box.setRect(cards.getFirst().x, cards.getFirst().y, WIDTH, cards.getFirst().height);
        for (var c : cards) { box.add(c.x, c.y); box.add(c.x + WIDTH, c.y + c.height); }
        return new Rectangle2D.Double(box.x - PAD, box.y - PAD, box.width + 2 * PAD, box.height + 2 * PAD);
    }

    Card hit(double x, double y) {
        for (var card : cards.reversed()) if (card.contains(x, y)) return card;
        return null;
    }

    // An arrow terminates at the referenced column. Route long links along a
    // free horizontal channel instead of drawing across intermediate tables.
    record Route(Path2D path, double x1, double y1, double x2, double y2, int direction) {}
    void move(Card card, double dx, double dy) {
        card.x += dx; card.y += dy;
        paths.clear(); topToBottom = null;
    }
    Route route(Wire wire) { return paths.computeIfAbsent(wire, this::routePath); }
    private Route routePath(Wire wire) {
        var a = wire.from.card;
        var b = wire.to.card;
        double y1 = a.center(wire.from.index), y2 = b.center(wire.to.index);
        double dx = b.x - a.x;
        boolean sameLane = Math.abs(dx) < WIDTH + 40;
        int out = sameLane ? (a.x == 0 ? -1 : 1) : dx > 0 ? 1 : -1;
        int in = sameLane ? out : -out;
        double x1 = a.x + (out > 0 ? WIDTH : 0), x2 = b.x + (in > 0 ? WIDTH : 0);
        double offset = 23 + wire.lane * 6;
        Path2D path;
        if (sameLane) {
            double x = (out > 0 ? Math.max(x1, x2) : Math.min(x1, x2)) + out * offset;
            if (a == b && y1 == y2) {
                y1 -= 6; y2 += 6;
            }
            path = rounded(x1,y1, x,y1, x,y2, x2,y2);
        } else if (Math.abs(dx) < 2 * WIDTH) {
            double x = (x1 + x2) / 2 + (wire.lane - 2) * Math.min(9, Math.abs(x1-x2)/9);
            path = rounded(x1,y1, x,y1, x,y2, x2,y2);
        } else {
            double start = x1 + out * offset, end = x2 + in * offset;
            double y = channel(Math.min(start, end), Math.max(start, end), (y1+y2)/2, 10 + wire.lane*3);
            path = rounded(x1,y1, start,y1, start,y, end,y, end,y2, x2,y2);
        }
        return new Route(path, x1, y1, x2, y2, -in);
    }

    private double channel(double left, double right, double desired, int pad) {
        if (topToBottom == null) topToBottom = cards.stream().sorted(Comparator.comparingDouble(c -> c.y)).toList();
        double low = Double.NEGATIVE_INFINITY, best = Double.NEGATIVE_INFINITY;
        for (var obstacle : topToBottom) {
            if (obstacle.x >= right || obstacle.x + WIDTH <= left) continue;
            double high = obstacle.y - pad;
            if (high >= low) {
                double candidate = Math.clamp(desired, low, high);
                if (Math.abs(desired - candidate) < Math.abs(desired - best)) best = candidate;
            }
            low = Math.max(low, obstacle.y + obstacle.height + pad);
        }
        double last = Math.max(low, desired);
        return Math.abs(desired - best) < Math.abs(desired - last) ? best : last;
    }

    private static Path2D rounded(double... points) {
        var p = new Path2D.Double();
        p.moveTo(points[0], points[1]);
        for (int i = 2; i < points.length - 2; i += 2) {
            double x = points[i], y = points[i+1];
            double ax = points[i-2] - x, ay = points[i-1] - y, bx = points[i+2] - x, by = points[i+3] - y;
            double r = Math.min(9, Math.min(Math.abs(ax+ay), Math.abs(bx+by))/2);
            p.lineTo(x + Math.signum(ax)*r, y + Math.signum(ay)*r);
            p.quadTo(x, y, x + Math.signum(bx)*r, y + Math.signum(by)*r);
        }
        p.lineTo(points[points.length-2], points[points.length-1]);
        return p;
    }
}
