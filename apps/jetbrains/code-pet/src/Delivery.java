package dev.let.codepet;

import java.awt.BasicStroke;
import java.awt.Color;
import java.awt.Graphics;
import java.awt.Graphics2D;
import java.awt.RenderingHints;
import java.awt.geom.AffineTransform;
import javax.swing.JComponent;
import javax.swing.JLayeredPane;
import static java.lang.Math.*;

/** A temporary, click-through visitor. All times use the customer's existing clock. */
final class Delivery extends JComponent {
    static final int TICKS = 270;
    private static final int ARRIVE = 50, HANDOFF = 126, LEAVE = 188, FIRST_SLICE = 140;
    private static final Color RED = new Color(0xE9433A), CRUST = new Color(0xBF612B),
            CHEESE = new Color(0xFFCE49), LID = new Color(0xFFEDC4), GREEN = new Color(0x46DF90);
    private final JLayeredPane pane;
    private Species species;
    private int origin;
    private boolean left;
    private int tick;

    Delivery(JLayeredPane pane) {
        this.pane = pane;
        pane.add(this, JLayeredPane.PALETTE_LAYER, 0);
    }
    @Override public boolean contains(int x, int y) { return false; }
    static boolean visiting(int t) { return t >= ARRIVE && t < LEAVE; }
    void follow(Pet pet, boolean left, int tick) {
        this.left = left;
        this.tick = tick;
        species = pet.species;
        int size = pet.getWidth();
        int dock = left ? pet.getX() + size : pet.getX();
        // Move only a two-sprite window. The box enters first, just outside the actual IDE edge.
        int edge = left ? size * 7 / 8 : pane.getWidth() - size * 7 / 8;
        double away = travelTicks(tick) / 50.;
        origin = (int)round(dock + (edge - dock) * away);
        int start = Math.clamp(left ? origin - 2 * size : origin, 0, pane.getWidth());
        int end = Math.clamp(left ? origin : origin + 2 * size, 0, pane.getWidth());
        setBounds(start, pet.getY(), end - start, size);
        repaint();
    }
    void dismiss() {
        pane.remove(this);
        pane.repaint(getBounds());
    }
    private static int travelTicks(int t) { return max(0, max(100 - t, t - 138)); }
    private static double progress(int t, int start, int end) {
        double p = Math.clamp((t - start) / (double)(end - start), 0, 1);
        return p * p * (3 - 2 * p);
    }
    @Override protected void paintComponent(Graphics graphics) {
        Graphics2D g = (Graphics2D) graphics.create();
        try {
            g.translate(origin - getX(), 0);
            g.scale((left ? -1 : 1) * getHeight() / 128., getHeight() / 128.);
            g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
            courier(g, tick, species, left);
        } finally { g.dispose(); }
    }
    private static void courier(Graphics2D g, int t, Species species, boolean left) {
        if (!visiting(t)) return;
        boolean returning = t >= 138;
        int steps = travelTicks(t);
        int frame = steps > 0 ? steps : max(0, t - HANDOFF);
        int x = 119;
        int bob = steps > 0 ? (int)round(5 * abs(sin(PI * steps / 5))) : 0;
        Graphics2D rider = (Graphics2D)g.create();
        try {
            rider.translate(x, 12);
            var action = steps > 0 ? Pet.Action.RUN : t >= HANDOFF ? Pet.Action.WAVE : Pet.Action.IDLE;
            // The route is mirrored, but the lettering on the Codex cloud must not be.
            var body = (Graphics2D) rider.create();
            try {
                if (left) { body.translate(116, 0); body.scale(-1, 1); }
                species.draw(body, 116, 0, action, frame, left == returning);
            } finally { body.dispose(); }
            int crown = switch (species) {
                case PENGUIN -> 1 - bob;
                case CLAWD -> 24 - bob;
                case DEEPSEEK -> (int)round(DeepSeek.bob(action, frame) * 116 / 64.) - 1;
                case CODEX -> (int)round(Codex.hover(frame, steps > 0) * 116 / 32.) - 22;
            };
            rider.translate(species == Species.DEEPSEEK ? (returning ? 17 : -17) : 0, crown);
            rider.setColor(RED);
            if (species == Species.PENGUIN) {
                rider.fillRoundRect(36, 0, 44, 21, 17, 17);
                rider.fillRoundRect(returning ? 39 : 22, 15, 55, 7, 5, 5);
                rider.fillRoundRect(41, 58, 34, 24, 6, 6);
                rider.setColor(Color.WHITE);
                rider.fillRect(45, 59, 5, 19);
                rider.fillRect(66, 59, 5, 19);
                rider.fillOval(52, 4, 12, 12);
            } else {
                rider.fillRect(33, 3, 50, 18);
                rider.fillRect(39, 0, 38, 4);
                rider.fillRect(returning ? 33 : 15, 17, 68, 7);
                rider.setColor(Color.WHITE);
                rider.fillRect(53, 5, 10, 10);
            }
        } finally { rider.dispose(); }
        if (t < HANDOFF) {
            double give = progress(t, 103, HANDOFF);
            int center = (int)round((x + 25) * (1 - give) + 64 * give);
            box(g, center, (int)round(74 - bob + 25 * give - 9 * sin(PI * give)));
        }
    }
    private static void box(Graphics2D g, int center, int y) {
        g.setColor(CRUST);
        g.fillRoundRect(center - 32, y - 10, 64, 23, 6, 6);
        g.setColor(RED);
        g.fillRoundRect(center - 32, y - 12, 64, 19, 5, 5);
        g.setColor(LID);
        g.fillRect(center - 31, y + 3, 62, 5);
        g.fillPolygon(new int[]{center - 10, center + 10, center}, new int[]{y - 10, y - 10, y + 2}, 3);
    }
    private static void phone(Graphics2D g, int t, Color handColor) {
        int y = 55 + (int)(68 * (1 - progress(t, 0, 10) + progress(t, 43, 53)));
        g.setColor(new Color(0x64748F));
        g.fillRoundRect(52, y, 33, 48, 9, 9);
        g.setColor(new Color(0x1B2233));
        g.fillRoundRect(55, y + 3, 27, 42, 6, 6);
        if (t < 31) {
            g.setColor(CHEESE);
            g.fillOval(58, y + 8, 21, 21);
            g.setColor(RED);
            g.fillOval(61, y + 14, 6, 6);
            g.fillOval(70, y + 18, 6, 6);
            g.setColor(GREEN);
            g.fillRoundRect(59, y + 33, 19, 6, 4, 4);
        } else {
            g.setColor(GREEN);
            g.setStroke(new BasicStroke(4));
            g.drawPolyline(new int[]{59, 66, 78}, new int[]{y + 22, y + 29, y + 15}, 3);
        }
        double tap = progress(t, 18, 29) - progress(t, 31, 40);
        g.setColor(handColor);
        g.setStroke(new BasicStroke(11, BasicStroke.CAP_ROUND, BasicStroke.JOIN_ROUND));
        g.drawLine(99, 69, (int)(88 - 18 * tap), (int)(75 + 15 * tap));
    }
    static boolean biting(int t) {
        int bite = (t - FIRST_SLICE) % 35;
        return t >= FIRST_SLICE && t < FIRST_SLICE + 105 && bite >= 15 && bite < 23;
    }
    static void customer(Graphics2D g, int t, Color handColor) {
        if (t < 53) phone(g, t, handColor);
        if (t < HANDOFF) return;
        if (t < FIRST_SLICE) {
            box(g, 64, 99);
            return;
        }
        if (t >= FIRST_SLICE + 105) {
            // One little heart after the last bite.
            int y = 40 - (t - FIRST_SLICE - 105);
            g.setColor(RED);
            g.fillOval(87, y, 14, 14);
            g.fillOval(98, y, 14, 14);
            g.fillPolygon(new int[]{88, 111, 100}, new int[]{y + 10, y + 10, y + 24}, 3);
            return;
        }
        int piece = (t - FIRST_SLICE) / 35, bite = (t - FIRST_SLICE) % 35;
        g.setColor(LID);
        g.fillRoundRect(31, 89, 66, 26, 7, 7);
        g.setColor(CRUST);
        g.fillRoundRect(31, 110, 66, 6, 4, 4);
        int remaining = (2 - piece) * 120;
        g.setColor(CHEESE);
        g.fillArc(36, 89, 56, 20, 0, remaining);
        g.setColor(RED);
        if (remaining > 0) g.fillOval(68, 91, 8, 6);
        if (remaining > 120) g.fillOval(47, 98, 8, 6);
        double lift = progress(bite, 0, 16) - progress(bite, 22, 34);
        int hand = (int)round(96 - lift * 25);
        g.setColor(handColor);
        g.setStroke(new BasicStroke(10, BasicStroke.CAP_ROUND, BasicStroke.JOIN_ROUND));
        g.drawLine(98, 68, 78, hand);
        if (bite >= 23) return;
        AffineTransform saved = g.getTransform();
        g.translate(66, hand);
        g.rotate(-.25 + .13 * lift);
        double scale = 1 - progress(bite, 16, 23);
        g.scale(scale, scale);
        g.setColor(CHEESE);
        g.fillPolygon(new int[]{-21, 21, 0}, new int[]{0, 0, -31}, 3);
        g.setColor(CRUST);
        g.fillRoundRect(-23, -5, 46, 9, 7, 7);
        g.setColor(RED);
        g.fillOval(-11, -14, 9, 9);
        g.fillOval(1, -21, 8, 8);
        g.setTransform(saved);
    }
}
