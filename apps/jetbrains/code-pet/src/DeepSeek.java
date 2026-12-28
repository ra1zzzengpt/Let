package dev.let.codepet;

import java.awt.Color;
import java.awt.Graphics;
import java.awt.Graphics2D;
import java.awt.RenderingHints;
import java.awt.image.BufferedImage;
import java.io.IOException;
import javax.imageio.ImageIO;
import static dev.let.codepet.Pet.Action.*;
import static java.lang.Math.*;

/** Left-facing body, tail and flipper sampled from the supplied whale on a 64-pixel grid. */
final class DeepSeek {
    private static final Color BLUE = new Color(0x4D6BFE), FOAM = new Color(0xD6FAFF),
            AQUA = new Color(0x57DEFF), MINT = new Color(0x57F1AE), CORAL = new Color(0xFF729C),
            GOLD = new Color(0xFFD355), ORANGE = new Color(0xFF943B), INK = new Color(0x111D42);
    private static final BufferedImage ATLAS = load();
    private static final BufferedImage BODY = ATLAS.getSubimage(0, 0, 64, 64),
            TAIL = ATLAS.getSubimage(64, 0, 64, 64), FIN = ATLAS.getSubimage(128, 0, 64, 64);
    private final Graphics2D g;
    private final int t;

    private static BufferedImage load() {
        try (var stream = DeepSeek.class.getResourceAsStream("/sprites/deepseek.png")) {
            return ImageIO.read(stream);
        } catch (IOException e) { throw new IllegalStateException(e); }
    }
    private DeepSeek(Graphics2D graphics, int tick) { g = graphics; t = tick; }
    static void draw(Graphics graphics, int size, Pet.Action action, int tick, boolean left) {
        var g = (Graphics2D)graphics.create();
        try {
            g.scale(size / 64., size / 64.);
            g.setRenderingHint(RenderingHints.KEY_INTERPOLATION, RenderingHints.VALUE_INTERPOLATION_NEAREST_NEIGHBOR);
            new DeepSeek(g, tick).pose(action, left);
        } finally { g.dispose(); }
    }
    static double breach(int tick) { return Math.clamp((tick - 14.) / 38, 0, 1); }
    static int bob(Pet.Action action, int tick) {
        return (int)round(2 * sin(tick * (action == RUN ? .31 : action == WALK ? .2 : .105)));
    }
    private void block(Color color, int x, int y, int w, int h) {
        g.setColor(color);
        g.fillRect(x, y, w, h);
    }
    private void pivot(BufferedImage image, int x, int y, double angle) {
        var orientation = g.getTransform();
        g.rotate(angle, x, y);
        g.drawImage(image, 0, 0, null);
        g.setTransform(orientation);
    }
    private void pose(Pet.Action action, boolean left) {
        var screen = g.getTransform();
        if (!left) { g.translate(64, 0); g.scale(-1, 1); }
        var facing = g.getTransform();
        boolean diving = action == SLIDE;
        boolean swim = action == WALK || action == RUN || diving;
        boolean sleeping = action == SLEEP;
        int bob = bob(action, t);
        double pitch = 0;
        // Leave room for the tip of the tail on its outward stroke.
        double scale = swim ? .93 : .97;
        int x = swim ? -2 : -1, y = bob;
        if (diving) {
            double p = breach(t);
            pitch = .63 * sin(2 * PI * p);
            scale = .8; x = 0;
            y = (int)round(12 * (1 - sin(PI * p)));
        } else if (action == SPOUT) {
            scale = .72; y = 12; x = 7;
        } else if (action == SONAR) {
            scale = .66; x = 9; y += 9;
        } else if (action == HELD || action == JUMP) {
            scale = .86; x = 0; pitch = .28 * sin(t * .28);
        } else if (action == LAND || sleeping) {
            y = 6;
        } else if (action == CODE || action == COFFEE || action == PIZZA) {
            scale = .87; x = 0; y -= 3;
        }
        g.translate(32 + x, 32 + y);
        g.rotate(pitch);
        g.scale(scale, action == LAND ? .8 + .2 * t / 8. : scale);
        g.translate(-32, -32);
        double beat = sin(t * (swim ? .34 : sleeping ? .07 : .16));
        pivot(TAIL, 50, 25, beat * (swim ? .34 : .11));
        g.drawImage(BODY, 0, 0, null);
        pivot(FIN, 37, 44, action == WAVE ? -.72 * abs(sin(t * .27)) : beat * .15);
        if (sleeping || t % 104 >= 100 || action == PIZZA && Delivery.biting(t)) {
            block(BLUE, 33, 30, 3, 2);
            block(INK, 32, 31, 4, 1);
        } else {
            block(INK, 33, 30, 3, 2);
            block(FOAM, 33, 30, 1, 1);
        }
        g.setTransform(facing);
        switch (action) {
            case SLIDE -> splash();
            case SPOUT -> fountain();
            case SONAR -> sonar();
            case COFFEE -> coffee();
            case CODE -> { g.setTransform(screen); terminal(); }
            case PIZZA -> {
                g.translate(64, 0); g.scale(-.5, .5);
                Delivery.customer(g, t, BLUE);
            }
            case SLEEP, LOOK, WALK, RUN -> {
                for (int i = 0; i < 3; i++) {
                    int age = (t + 13 * i) % 39;
                    int bx = swim ? 53 + age / 6 : 6 + (int)round(3 * sin(age * .19));
                    bubble(bx, (swim ? 44 : 39) - age, 2 + i % 2);
                }
            }
            default -> { }
        }
    }
    private void bubble(int x, int y, int r) {
        block(AQUA, x - r + 1, y - r, 2 * r - 1, 1);
        block(AQUA, x - r + 1, y + r, 2 * r - 1, 1);
        block(AQUA, x - r, y - r + 1, 1, 2 * r - 1);
        block(AQUA, x + r, y - r + 1, 1, 2 * r - 1);
        block(FOAM, x - r + 1, y - r + 1, 2, 1);
    }
    private void splash() {
        if (breach(t) > 0 && breach(t) < 1) {
            for (int i = 0; i < 3; i++) bubble(48 + i * 5, 39 + (t + i * 7) % 20, 2);
            return;
        }
        int age = t <= 14 ? t : t - 52;
        for (int x = 2; x < 60; x += 5) {
            int wave = (int)round(2 * sin(x * .4 + age * .55));
            block(AQUA, x, 58 + wave, 5, 3);
            block(FOAM, x, 57 + wave, 5, 1);
        }
        for (int i = 0; i < 8; i++) {
            double p = (age + i % 4) / 17.;
            if (p < 1) block(i % 2 == 0 ? FOAM : AQUA, (int)(31 + (i < 4 ? -1 : 1) * (12 + p * 16)),
                    (int)(57 - (65 + i % 4 * 13) * p * (1 - p)), 3, 3);
        }
    }
    private void fountain() {
        // Two jets trace the lobes of a heart, then fall back as droplets.
        if (t <= 56) block(AQUA, 29, 24, 3, 6);
        for (int side : new int[]{-1, 1}) {
            for (int i = 0; i < 30; i++) {
                int age = t - i;
                if (age < 0 || age > 68) continue;
                double a = PI * (1 - i / 29.);
                int x = 29 + side * (int)round(13 * pow(sin(a), 3));
                int y = 12 - (int)round(.68 * (13 * cos(a) - 5 * cos(2 * a) - 2 * cos(3 * a) - cos(4 * a)));
                int fall = max(0, age - 50);
                if (fall > 0 && i % 3 != 0) continue;
                block(age % 9 < 3 ? FOAM : AQUA, x, y + fall * fall / 12, 3, 3);
            }
        }
        if (t > 26 && t < 76) {
            block(CORAL, 26, 10, 3, 3); block(CORAL, 31, 10, 3, 3);
            for (int i = 0; i < 4; i++) block(CORAL, 26 + i, 13 + i, 8 - 2 * i, 1);
        }
    }
    private void sonar() {
        if (t < 68) {
            for (int i = 0; i < 3; i++) {
                int r = (t + i * 12) % 36;
                g.setColor(i == 1 ? MINT : AQUA);
                g.drawArc(26 - r, 36 - r, r * 2, r * 2, 97, 112);
            }
        }
        if (t < 46) return;
        double p = (t - 46) / 79.;
        int x = (int)round(4 + 56 * p * p), y = (int)round(27 - 19 * sin(p * PI) + 2 * sin(t * .31));
        block(ORANGE, x - 5, y - 2, 3, 5);
        block(GOLD, x - 2, y - 3, 7, 7);
        block(ORANGE, x + 5, y - 1, 2, 3);
        block(INK, x + 3, y - 1, 2, 2);
        bubble(x - 9, y - t % 11, 2);
    }
    private void coffee() {
        int sip = (int)round(7 * max(0, sin((t - 18) * .1)));
        int y = 43 - sip;
        block(FOAM, 12, y, 16, 13);
        block(INK, 14, y, 12, 2);
        block(CORAL, 12, y + 8, 16, 3);
        block(FOAM, 28, y + 2, 5, 7);
        block(BLUE, 28, y + 4, 3, 3);
        for (int i = 0; i < 2; i++) block(FOAM, 16 + 6 * i, y - 4 - (t / 3 + 5 * i) % 9, 2, 4);
    }
    private void terminal() {
        int y = 42 + max(0, 15 - t) + max(0, t - 185);
        block(FOAM, 14, y, 36, 20);
        block(INK, 16, y + 2, 32, 16);
        block(AQUA, 10, y + 19, 44, 3);
        if (t < 147) {
            for (int i = 0; i < 3; i++) {
                block(i == 1 ? MINT : AQUA, 19 + 3 * i, y + 4 + 4 * i, Math.clamp(t % 45 - 10 * i, 0, 23 - 5 * i), 2);
                int age = (t + i * 20) % 60;
                int x = (i == 1 ? 53 : 9) + (int)round(3 * sin(age * .17));
                bubble(x, 53 - age, 6);
                for (int k = -2; k <= 2; k++) block(FOAM, x + (i == 1 ? 1 : -1) * (1 - abs(k)), 53 - age + k, 2, 1);
            }
        } else {
            for (int i = 0; i < 5; i++) block(MINT, 24 + i, y + 9 + i, 3, 3);
            for (int i = 0; i < 10; i++) block(MINT, 29 + i, y + 13 - i, 3, 3);
        }
    }
}
