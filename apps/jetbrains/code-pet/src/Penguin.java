package dev.let.codepet;

import java.awt.BasicStroke;
import java.awt.Color;
import java.awt.Graphics;
import java.awt.Polygon;
import java.awt.Graphics2D;
import java.awt.RenderingHints;
import java.awt.geom.Ellipse2D;
import java.awt.geom.Path2D;
import java.awt.geom.RoundRectangle2D;
import java.awt.image.BufferedImage;
import java.io.IOException;
import javax.imageio.ImageIO;
import static dev.let.codepet.Pet.Action.*;
import static java.lang.Math.*;

/** Seven aligned cutouts of the supplied 100 x 121 pixel Tux. */
final class Penguin {
    private static final BufferedImage ATLAS = load();
    private enum Part {
        BODY, LEFT_WING, RIGHT_WING, LEFT_FOOT, RIGHT_FOOT, FACE, EYES_CLOSED;
        final BufferedImage image = ATLAS.getSubimage(ordinal() * 100, 0, 100, 121);
    }
    private static final Color[] CUPS = {new Color(0x53E0B4), new Color(0xFF817F),
            new Color(0xB29AFF), new Color(0x6ECAFF), new Color(0xFFCB56)};
    private final Graphics2D g;
    private final Color cupColor;
    private final int t;

    private static BufferedImage load() {
        try (var stream = Penguin.class.getResourceAsStream("/sprites/tux.png")) {
            return ImageIO.read(stream);
        } catch (IOException e) {
            throw new ExceptionInInitializerError(e);
        }
    }
    static void draw(Graphics graphics, int size, int slot, Pet.Action action, int tick, boolean left) {
        Graphics2D g = (Graphics2D) graphics.create();
        try {
            g.setRenderingHint(RenderingHints.KEY_INTERPOLATION, RenderingHints.VALUE_INTERPOLATION_NEAREST_NEIGHBOR);
            g.translate(left ? size : 0, 0);
            g.scale((left ? -1 : 1) * size / 128., size / 128.);
            new Penguin(g, slot, tick).pose(action);
        } finally { g.dispose(); }
    }
    private Penguin(Graphics2D g, int slot, int tick) {
        this.g = g;
        cupColor = CUPS[slot % CUPS.length];
        t = tick;
    }
    private double phase(int start, int end) {
        double v = Math.clamp((t - start) / (double)(end - start), 0, 1);
        return v * v * (3 - 2 * v);
    }
    private void pivot(Part part, int x, int y, double angle, double lift) {
        var saved = g.getTransform();
        g.translate(0, -lift);
        g.rotate(angle, x, y);
        g.drawImage(part.image, 0, 0, null);
        g.setTransform(saved);
    }
    private static final Color GOLD = new Color(0xF1BF00);
    private static final Polygon FOOT = new Polygon(
            new int[]{-9, -6, 3, 10, 16, 20, 20, 16, -6, -9},
            new int[]{-4, -11, -11, -8, -8, -5, -2, 0, 0, -2}, 10);

    // Alternate stance and swing. The grounded foot stays put in window coordinates;
    // the other rolls forward heel-first. Body bob never raises the supporting foot.
    private void standingFoot(int side, Pet.Action action, boolean walking, boolean flying) {
        double step = walking ? (t / (double)Pet.stepTicks(action) + (side < 0 ? 1 : 0)) % 2 : 0;
        double swing = max(0, step - 1);
        double offset = !walking ? 0 : Pet.stepLength(action) *
                (step <= 1 ? .5 - step : -.5 * cos(PI * swing));
        double lift = (action == RUN ? 16 : 11) * sin(PI * swing);
        double hip = 64 + side * 11;
        double ankle = 64 + side * (flying ? 23 : 15) + offset;
        double bottom = 125 - lift - (flying ? 5 : 0);
        stroke(Color.BLACK, 13, hip, 100, hip, 110, ankle, bottom - 8);
        stroke(GOLD, 7, hip, 109, hip, 113, ankle, bottom - 8);
        var saved = g.getTransform();
        g.translate(ankle, bottom);
        if (!walking && side < 0) g.scale(-1, 1);
        g.rotate(flying ? -.35 : .34 * sin(2 * PI * swing));
        g.setStroke(new BasicStroke(4, BasicStroke.CAP_ROUND, BasicStroke.JOIN_ROUND));
        g.setColor(Color.BLACK);
        g.draw(FOOT);
        g.setColor(GOLD);
        g.fill(FOOT);
        g.setTransform(saved);
    }

    private void slide() {
        double dive = phase(3, 15) - phase(54, Pet.SLIDE_TICKS);
        var saved = g.getTransform();
        double kick = sin(t * .58) * dive;
        // Move both feet behind the body as it tips forward, keeping the belly on the floor.
        for (int side : new int[]{-1, 1}) {
            g.translate(64 - 44 * dive + side * (15 - 10 * dive), 125 - dive * (32 + side * 7) + side * kick * 5);
            g.rotate(-dive * .95);
            g.scale(1 - .18 * dive, 1 - .1 * dive);
            if (side < 0 || dive > .5) g.scale(-1, 1);
            g.setStroke(new BasicStroke(4));
            g.setColor(Color.BLACK);
            g.draw(FOOT);
            g.setColor(GOLD);
            g.fill(FOOT);
            g.setTransform(saved);
        }
        g.translate(64, 64 + dive * 35 - 8 * sin(PI * dive));
        g.rotate(1.43 * dive);
        g.scale(.91 - .13 * dive, .91);
        g.translate(-50, -57);
        g.drawImage(Part.BODY.image, 0, 0, null);
        pivot(Part.LEFT_WING, 33, 47, .28 * dive + kick * .2, 0);
        g.translate(-13 * dive, 0);
        pivot(Part.RIGHT_WING, 67, 47, -.75 * dive, 0);
        g.translate(13 * dive, 0);
        // Keep the eyes upright while the rest of the sprite rotates.
        g.translate(50, 27 - 8 * dive);
        g.rotate(-1.43 * dive);
        oval(Color.BLACK, -21, -22, 42, 44);
        g.drawImage(Part.FACE.image, -47, -28, null);
        g.setTransform(saved);
        if (dive > .8) {
            for (int i = 0; i < 3; i++) {
                int x = 26 - (t * 3 + i * 7) % 25;
                g.setColor(new Color(189, 226, 255, 170));
                g.fillRoundRect(x, 109 + i * 7, 9 + i * 4, 3, 3, 3);
            }
        }
    }

    private void pose(Pet.Action a) {
        if (a == SLIDE) {
            slide();
            return;
        }
        boolean walking = a == WALK || a == RUN, flying = a == HELD || a == JUMP;
        boolean seated = a == COFFEE || a == SLEEP || a == CODE || a == PIZZA;
        double stride = walking ? sin(PI * t / Pet.stepTicks(a)) : 0;
        double sleep = a == SLEEP ? phase(0, 17) : 0;
        double wave = a == WAVE ? phase(0, 8) * (1 - phase(37, 46)) : 0;
        double look = a == LOOK ? phase(0, 14) - 2 * phase(25, 45) + phase(60, 74) : 0;
        double cup = a == COFFEE ? phase(0, 16) * (1 - phase(121, 137)) : 0;
        double sip = a == COFFEE ? phase(20, 38) - phase(48, 62) + phase(73, 89) - phase(98, 115) : 0;
        double laptop = a == CODE ? phase(0, 14) - phase(186, Pet.CODE_TICKS) : 0;
        double lid = a == CODE ? phase(15, 36) - phase(165, 185) : 0;
        boolean typing = a == CODE && t >= 38 && t < 146 && (t - 38) % 38 < 30;
        double bounce = (a == RUN ? 5 : 3) * abs(stride);
        double squash = a == LAND ? .23 * sin(PI * (t + 1) / 9) : sleep * .24;
        double breath = sin(t * (sleep > .5 ? .115 : .085)) * (.012 + .014 * sleep);
        var origin = g.getTransform();
        if (!seated) {
            standingFoot(-1, a, walking, flying);
            standingFoot(1, a, walking, flying);
        }
        g.translate(64 - laptop * 17, seated ? 126 : 115 - bounce);
        g.rotate(walking ? stride * .07 + (a == RUN ? .08 : 0) : a == HELD ? .12 * sin(.27 * t) : 0);
        g.scale((seated ? 1 - laptop * .12 : .91) + .35 * squash,
                (seated ? 1 - laptop * .04 : .91) - squash + breath);
        g.translate(-50, seated ? -121 : -113);
        g.drawImage(Part.BODY.image, 0, 0, null);
        boolean closed = (a == PIZZA && Delivery.biting(t)) || sleep > .42 || sip > .83 || t % 93 == 24 || t % 93 == 25;
        g.drawImage((closed ? Part.EYES_CLOSED : Part.FACE).image,
                (int)round(look * 4 + (walking ? 4 : 0) + lid * 5),
                (int)round(sleep * 4 + sip * 2 + lid * 3 + (typing ? sin(t * .81) * 1.5 : 0)), null);
        double flap = flying ? 1.17 + .35 * cos(t * .6) : 0;
        double reach = cup * .99 + sip * .93;
        double swing = walking ? .38 * cos(PI * t / Pet.stepTicks(a)) : 0;
        if (lid <= .75) {
            pivot(Part.LEFT_WING, 33, 47, flap + swing - reach - laptop * .9, 0);
            pivot(Part.RIGHT_WING, 67, 47, -flap + swing + reach - wave * (1.83 + .28 * sin(t * .47)), 0);
        }
        if (seated) {
            g.drawImage(Part.LEFT_FOOT.image, 0, 0, null);
            g.drawImage(Part.RIGHT_FOOT.image, 0, 0, null);
        }
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
        if (a == PIZZA) {
            g.setTransform(origin);
            Delivery.customer(g, t, Color.BLACK);
        } else if (laptop > 0) {
            g.setTransform(origin);
            laptop(laptop, lid, typing);
        } else if (cup > 0) {
            g.translate(-14, -5);
            g.scale(2, 2);
            mug(cup, sip);
        } else if (sleep > .6) {
            g.setTransform(origin);
            g.scale(2, 2);
            dreams();
        }
    }

    private static final Color CASE = new Color(0xA6B4CB), SCREEN = new Color(0x192139),
            BLUE = new Color(0x78C7FF), LILAC = new Color(0xC9A1FF), GREEN = new Color(0x69F5B3);

    private void laptop(double visible, double lid, boolean typing) {
        g.translate(0, 35 * (1 - visible));
        // Hinged lid folds down over the keyboard. Its bottom edge stays at the hinge.
        g.setColor(CASE.darker());
        g.fillRoundRect(34, 113, 86, 11, 6, 6);
        g.setColor(CASE);
        g.fillPolygon(new int[]{34, 68, 120, 87}, new int[]{116, 99, 99, 116}, 4);
        g.setColor(SCREEN);
        for (int row = 0; row < 3; row++) {
            for (int col = 0; col < 6; col++) g.fillRect(61 + col * 7 - row * 6, 102 + row * 4, 5, 3);
        }
        if (lid > .75) {
            double tap = typing ? 6 * sin((t - 38) * 1.35) : 0;
            stroke(Color.BLACK, 11, 26, 72, 12, 96, 48, 101 + tap);
            stroke(Color.BLACK, 10, 72, 73, 62, 87, 63, 99 - tap);
        }
        var saved = g.getTransform();
        g.translate(68, 101);
        double angle = lid * 1.72;
        // Project the depth axis to a diagonal on the desk and vertical when open.
        g.transform(new java.awt.geom.AffineTransform(1, 0, .8 * cos(angle),
                sin(angle) - .38 * cos(angle), 0, 0));
        g.setColor(CASE);
        g.fillRoundRect(0, -42, 52, 43, 6, 6);
        if (lid > .32) {
            g.setColor(SCREEN);
            g.fillRoundRect(3, -39, 46, 36, 4, 4);
            if (t >= 146 && t < 166) {
                g.setColor(GREEN);
                g.setStroke(new BasicStroke(5, BasicStroke.CAP_ROUND, BasicStroke.JOIN_ROUND));
                g.drawPolyline(new int[]{15, 23, 38}, new int[]{-21, -13, -29}, 3);
            } else {
                // Decorative syntax bars only; never inspect the user's editor or keyboard.
                int progress = max(0, t - 38) % 38;
                for (int line = 0; line < 5; line++) {
                    int width = min(max(0, progress - line * 6) * 5, 29 - (line % 3) * 6);
                    g.setColor(line % 2 == 0 ? BLUE : LILAC);
                    g.fillRect(line % 2 == 0 ? 8 : 15, -34 + line * 6, width, 3);
                }
                if (t % 12 < 8) {
                    g.setColor(GREEN);
                    g.fillRect(41, -34 + min(4, progress / 6) * 6, 3, 4);
                }
            }
        }
        g.setTransform(saved);
    }
    private void oval(Color color, double x, double y, double w, double h) {
        g.setColor(color);
        g.fill(new Ellipse2D.Double(x, y, w, h));
    }
    private void stroke(Color color, double width, double x, double y, double cx, double cy,
                        double endX, double endY) {
        var path = new Path2D.Double();
        path.moveTo(x, y);
        path.quadTo(cx, cy, endX, endY);
        g.setColor(color);
        g.setStroke(new BasicStroke((float)width, BasicStroke.CAP_ROUND, BasicStroke.JOIN_ROUND));
        g.draw(path);
    }
    private void mug(double visible, double sip) {
        g.translate(29 - sip, 39 - 12 * sip + 4 * (1 - visible));
        g.scale(visible, visible);
        for (int i = 0; i < 2; i++) {
            double p = (t + i * 13) % 26 / 26.;
            stroke(new Color(183, 218, 234, (int) (200 * sin(p * PI) * (1 - sip))),
                    1.6, i * 5 - 2, -6 - p * 9, sin(p * 8) * 5, -10 - p * 9, i * 5, -13 - p * 9);
        }
        g.rotate(-.43 * sip);
        stroke(cupColor.darker(), 2.8, 6, -4, 15, -3, 6, 3);
        g.setColor(cupColor.darker());
        g.fill(new RoundRectangle2D.Double(-7, -6, 14, 13, 5, 5));
        g.setColor(cupColor);
        g.fill(new RoundRectangle2D.Double(-7, -6, 13, 11, 5, 5));
        oval(Color.WHITE, -7, -8, 14, 4);
        oval(new Color(0x77412F), -6, -7, 12, 3);
        stroke(Color.WHITE, 1.6, -3, 0, 0, 3, 3, 0);
    }
    private void dreams() {
        for (int i = 0; i < 2; i++) {
            double p = (t + i * 28) % 56 / 56.;
            double x = 43 + p * 9, y = 17 - p * 15, size = 4 + p * 3;
            g.setColor(new Color(131, 175, 241, (int) (255 * sin(p * PI))));
            g.setStroke(new BasicStroke(1.8f));
            var z = new Path2D.Double();
            z.moveTo(x, y); z.lineTo(x + size, y); z.lineTo(x, y + size); z.lineTo(x + size, y + size);
            g.draw(z);
        }
    }
}
