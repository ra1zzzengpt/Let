package dev.let.codepet;

import java.awt.Color;
import java.awt.Graphics;
import java.awt.Graphics2D;
import static dev.let.codepet.Pet.Action.*;
import static java.lang.Math.*;

/** A hovering pixel cloud. Only the motion is directional, never the prompt. */
final class Codex {
    private static final Color VIOLET = new Color(0xB8AEFF), SKY = new Color(0x86A8FF),
            BLUE = new Color(0x697CFF), INDIGO = new Color(0x4C51F4), SHINE = new Color(0xDEE0FF),
            MINT = new Color(0x6DF5CA), PINK = new Color(0xFF7387), GOLD = new Color(0xFFCE55),
            INK = new Color(0x25297B), WHITE = Color.WHITE;
    private static final Color[] SPARKS = {SHINE, MINT, GOLD, PINK, VIOLET};
    private final Graphics2D g;
    private final int t;

    private Codex(Graphics2D g, int tick) { this.g = g; t = tick; }
    static void draw(Graphics graphics, int size, int slot, Pet.Action action, int tick, boolean left) {
        var g = (Graphics2D)graphics.create();
        try {
            g.scale(size / 32., size / 32.);
            new Codex(g, tick).pose(action, left);
        } finally { g.dispose(); }
    }
    private void block(Color color, int x, int y, int w, int h) {
        g.setColor(color);
        g.fillRect(x, y, w, h);
    }
    private void star(Color c, int x, int y) {
        block(c, x - 1, y, 3, 1);
        block(c, x, y - 1, 1, 3);
    }
    private void cloud() {
        block(VIOLET, 10, 0, 9, 2);
        block(VIOLET, 7, 2, 15, 3);
        block(VIOLET, 22, 4, 3, 4);
        block(SKY, 5, 5, 20, 4);
        block(SKY, 3, 7, 24, 4);
        block(SKY, 1, 10, 28, 4);
        block(SKY, 8, 8, 10, 9);
        block(BLUE, 2, 14, 28, 4);
        block(BLUE, 4, 18, 24, 2);
        block(BLUE, 6, 20, 18, 2);
        block(INDIGO, 8, 22, 14, 1);
        block(INDIGO, 17, 23, 4, 1);
        block(SHINE, 10, 0, 6, 1);
        block(SHINE, 7, 2, 3, 1);
        block(SHINE, 5, 5, 2, 2);
        block(SHINE, 3, 7, 1, 3);
        block(SHINE, 1, 10, 1, 3);
        block(VIOLET, 14, 5, 4, 1);
        block(SKY, 6, 14, 8, 1);
        block(INDIGO, 19, 20, 5, 2);
    }
    static int hover(int tick, boolean moving) {
        return 5 + (int)round(sin(tick * (moving ? .3 : .14)) * 1.5);
    }
    private void pose(Pet.Action action, boolean left) {
        boolean turbo = action == SLIDE;
        boolean moving = action == WALK || action == RUN || turbo;
        boolean failed = action == CODE && t >= 88 && t < 115;
        int y = action == SLEEP ? 8 : action == LAND ? 7 : hover(t, moving);
        int dx = failed ? (t / 2) % 3 - 1 : moving ? (left ? -1 : 1) : 0;
        if (action == CODE && t >= 160) y = 5 - (int)round(4 * abs(sin((t - 160) * .22)));
        if (turbo) {
            for (int i = 0; i < 3; i++) block(i == 1 ? WHITE : VIOLET, left ? 22 : 0, 14 + i * 4, 10, 2);
        }
        var origin = g.getTransform();
        g.translate(dx, y);
        cloud();
        switch (action) {
            case SLEEP -> {
                for (int x : new int[]{8, 19}) block(WHITE, x, 13, 5, 2);
                int z = -3 - t / 6 % 6;
                block(SHINE, 22, z, 5, 1);
                block(SHINE, 22, z + 4, 5, 1);
                for (int i = 1; i < 4; i++) block(SHINE, 26 - i, z + i, 1, 1);
            }
            case CODE -> terminal(failed);
            case COFFEE -> {
                block(WHITE, 8, 9, 15, 8);
                block(WHITE, 23, 11, 2, 4);
                block(INK, 9, 10, 13, 6);
                for (int i = 0; i <= min(3, t / 30); i++) block(t < 30 ? PINK : MINT, 10 + i * 3, 11, 2, 4);
                if (t > 95) star(GOLD, 23, 6);
            }
            default -> {
                int gaze = action == LOOK ? (int)round(2 * sin(t * .1)) : 0;
                if (action == PIZZA && Delivery.biting(t)) {
                    for (int x : new int[]{8, 19}) block(WHITE, x, 11, 5, 2);
                } else {
                    for (int i = -4; i <= 4; i++) block(WHITE, 12 + gaze - abs(i) / 2, 12 + i, 2, 2);
                    if (t % 34 < 30) block(WHITE, 17 + gaze, 16, 7, 2);
                }
                if (action == WAVE) star(GOLD, left ? 3 : 28, (int)round(4 + 3 * sin(t * .35)));
                if (action == HELD || action == JUMP) star(WHITE, 4, 22);
            }
        }
        if (action == PIZZA) {
            g.setTransform(origin);
            if (left) { g.translate(32, 0); g.scale(-1, 1); }
            g.scale(.25, .25);
            Delivery.customer(g, t, INDIGO);
        }
    }
    private void terminal(boolean failed) {
        if (t < 26) {
            for (int i = 0; i < 3; i++) block(WHITE, 9 + i * 5, (t / 4) % 3 == i ? 10 : 13, 3, 3);
        } else if (failed) {
            for (int i = -4; i <= 4; i++) {
                block(PINK, 15 - i, 11 + i, 2, 2);
                block(PINK, 15 + i, 11 + i, 2, 2);
            }
        } else if (t >= 160) {
            for (int i = 0; i < 4; i++) block(MINT, 9 + i, i + 12, 3, 3);
            for (int i = 0; i < 9; i++) block(MINT, 13 + i, 16 - i, 3, 3);
            for (int i = 0; i < 5; i++) block(SPARKS[i], 4 + i * 5, (t - 160 + i * 5) % 8, 2, 2);
        } else {
            int progress = t < 88 ? t - 26 : t - 115;
            for (int i = 0; i < 4; i++) block(i % 2 == 0 ? WHITE : MINT, 8 + i % 2 * 3,
                    8 + i * 3, Math.clamp(progress - i * 8, 0, 14 - i % 2 * 6), 2);
        }
    }
}
