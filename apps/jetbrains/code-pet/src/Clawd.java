package dev.let.codepet;

import java.awt.Color;
import java.awt.Graphics;
import java.awt.Graphics2D;
import static dev.let.codepet.Pet.Action.*;
import static java.lang.Math.*;

/** Pixel puppet sampled from the supplied image. One source cell is two drawing units. */
final class Clawd {
    private static final Color CLAY = new Color(0xD87757), SHADE = new Color(0xAA503D),
            GOLD = new Color(0xFFCE55), MINT = new Color(0x60F2AB), BLUE = new Color(0x75C9FF),
            PINK = new Color(0xFF7289), CASE = new Color(0xB6BBD6), SCREEN = new Color(0x171C30);
    private static final Color PLUM = new Color(0x571B30), PAPER = new Color(0xF5EAD2),
            COVER = new Color(0x40397F), CUP = new Color(0xB1AFA5), CAPE = new Color(0xAC3D39);
    private static final Color[] ACCENTS = {BLUE, GOLD, MINT, PINK, new Color(0xBD98FF)};
    private final Graphics2D g;
    private final int t;

    private Clawd(Graphics2D g, int tick) { this.g = g; t = tick; }

    static void draw(Graphics graphics, int size, int slot, Pet.Action action, int tick, boolean left) {
        var g = (Graphics2D)graphics.create();
        try {
            if (left) g.translate(size, 0);
            g.scale((left ? -1 : 1) * size / 32., size / 32.);
            new Clawd(g, tick).pose(action, left);
        } finally { g.dispose(); }
    }

    private void block(Color color, int x, int y, int w, int h) {
        g.setColor(color);
        g.fillRect(x, y, w, h);
    }
    private void pose(Pet.Action a, boolean left) {
        if (a == FLY) { hero(); return; }
        if (a == SKATE) { skateboard(); return; }
        if (a == READ || a == COFFEE) { breakTime(a == READ); return; }
        boolean squint = a == SQUINT && t > 4 && t < 38;
        boolean walking = a == WALK || a == RUN;
        boolean airborne = a == JUMP || a == HELD;
        boolean success = a == CODE && t >= 163;
        boolean sleeping = a == SLEEP;
        boolean low = a == SLIDE || sleeping;
        boolean wave = a == WAVE || airborne || success;
        double stride = walking ? sin(PI * t / Pet.stepTicks(a)) : 0;
        int lift = low ? 1 : (int)round(2 * abs(stride));
        int height = squint ? 14 : low ? 11 : a == LAND ? 13 + t * 3 / 8 : 16;
        int base = low ? 30 : 28 - lift;
        if (success) base -= (int)round(4 * abs(sin((t - 163) * .24)));
        if (sleeping) height += (int)round(cos(t * .13));
        int top = base - height;
        // Four feet, with opposite pairs alternating. Keep the 16 x 16 reference pose at rest.
        for (int i = 0; i < 4; i++) {
            int x = 6 + i * 4 + (i >= 2 ? 6 : 0);
            double step = (i % 2 == 0 ? 1 : -1) * stride;
            int raised = (int)round(max(0, step) * 3);
            if (airborne) x += i < 2 ? -2 : 2;
            if (step > .25) x += 2;
            block(CLAY, x, base, 2, airborne || success ? 3 : 32 - base - raised);
        }
        block(CLAY, 4, top, 24, height);
        int hand = base - 6;
        int swing = (int)round(2 * stride);
        block(CLAY, 0, hand + swing, 4, 4);
        block(CLAY, 28, hand - swing, 4, 4);
        if (wave) {
            block(CLAY, 29, top + 3 + (int)round(sin(t * .5) * 2), 3, 10);
            if (airborne || success) block(CLAY, 0, top + 4, 3, 10);
        }
        if (a == SLIDE) {
            for (int i = 0; i < 3; i++) block(CASE, (t + i * 2) % 4, 26 + 2 * i, 4, 1);
        }
        int gaze = walking ? 1 : a == LOOK ? (int)round(2 * sin(t * .1)) : 0;
        boolean closed = sleeping || t % 93 >= 90 || a == PIZZA && Delivery.biting(t);
        for (int eye : new int[]{8 + gaze, 22 + gaze}) {
            if (squint) {
                int inward = eye < 16 ? 1 : -1;
                for (int i = -2; i <= 2; i++) block(Color.BLACK, eye + inward * (1 - abs(i)), top + 5 + i, 2, 1);
            } else if (closed) block(Color.BLACK, eye - 1, top + 6, 4, 1);
            else if (success) {
                block(Color.BLACK, eye, top + 4, 2, 1);
                block(Color.BLACK, eye - 1, top + 5, 1, 2);
                block(Color.BLACK, eye + 2, top + 5, 1, 2);
            } else block(Color.BLACK, eye, top + 4, 2, 4);
        }
        // Text, keyboard and props stay readable when the pet turns around.
        if (left && a != PIZZA) { g.translate(32, 0); g.scale(-1, 1); }
        switch (a) {
            case SLEEP -> {
                int y = 12 - (t / 4) % 12;
                block(BLUE, 21, y, 5, 1);
                for (int i = 1; i < 4; i++) block(BLUE, 25 - i, y + i, 1, 1);
                block(BLUE, 21, y + 4, 5, 1);
            }
            case JUGGLE -> juggle();
            case LOOK -> think();
            case CODE -> terminal();
            case PIZZA -> {
                g.scale(.25, .25);
                Delivery.customer(g, t, CLAY);
            }
            default -> { }
        }
    }
    private void think() {
        for (int i = 0; i < 3; i++) block((t / 5) % 3 == i ? GOLD : CASE, 10 + i * 5, 5, 3, 3);
    }
    private void juggle() {
        // Three staggered arcs, alternating the catching hand on each pass.
        for (int i = 0; i < 3; i++) {
            double phase = (t + i * 10) % 30 / 15.;
            double u = phase < 1 ? phase : 2 - phase;
            // Incoming and outgoing balls cross at different heights.
            int x = (int)round(1 + 26 * u);
            int y = (int)round(19 - (phase < 1 ? 72 : 52) * u * (1 - u));
            block(ACCENTS[i], x, y, 4, 4);
            block(Color.WHITE, x + 1, y + 1, 1, 1);
            if (y > 12) block(CLAY, x < 16 ? 0 : 28, 20, 4, 3);
        }
    }
    private void hero() {
        // A stepped silhouette keeps the pixels crisp even while banking.
        int flutter = (int)round(2 * sin(t * .45));
        int bank = (int)round(sin(t * .17));
        for (int i = 0; i < 6; i++) {
            int hem = 29 - i / 2 + (int)round(2 * sin(t * .45 - i));
            block(CAPE, 2 + 4 * i, 15, 4, hem - 15);
        }
        block(CLAY, 4, 9 + bank, 8, 14);
        block(CLAY, 10, 8, 10, 15);
        block(CLAY, 20, 7 - bank, 8, 16);
        block(SHADE, 21, 4, 5, 5);
        block(CLAY, 21, 1, 5, 5);
        block(CLAY, 0, 17, 5, 5);
        block(CLAY, 27, 21, 3, 4);
        for (int i = 0; i < 4; i++) block(CLAY, 5 + i * 6, 22, 3, 4 + (i % 2 == 0 ? flutter : -flutter));
        block(Color.BLACK, 8, 12 + bank, 3, 3);
        block(Color.BLACK, 22, 11 - bank, 3, 3);
        block(CAPE, 4, 16, 3, 2);
        block(CAPE, 7, 17, 18, 2);
        block(CAPE, 25, 16, 3, 2);
        block(CAPE, 14, 16, 4, 4);
        block(CAPE, 12, 20, 2, 2);
        block(CAPE, 18, 20, 2, 2);
    }
    private void skateboard() {
        boolean air = t >= 23 && t <= 61;
        int tilt = air ? (int)round(-3 * sin(2 * PI * (t - 23) / 38)) : 0;
        int crouch = air ? 0 : (int)round(3 * exp(-pow((t - 22) / 5., 2)) + 3 * exp(-pow((t - 62) / 5., 2)));
        int top = (air ? 3 : 6) + crouch;
        block(SHADE, 5, top, 5, 13);
        block(CLAY, 8, top, 13, 13);
        block(CLAY, 21, top + 1, 5, 12);
        block(SHADE, 1, top + 3, 3, 4);
        block(CLAY, 4, top + 3, 4, 4);
        block(CLAY, 26, top + 4, 4, 4);
        for (int x : new int[]{12, 22}) block(Color.BLACK, x, top + 4, 2, 2);
        for (int i = 0; i < 4; i++) {
            int x = 6 + i * 5;
            int foot = (air ? 19 : 25) + (i < 2 ? -tilt : tilt) + (air ? i % 2 : 0);
            block(i == 0 ? SHADE : CLAY, x, top + 12, 2, foot - top - 12);
            block(CLAY, x + 1, foot - 1, 2, 2);
        }
        int deck = air ? 23 : 26;
        for (int x = 2; x < 30; x += 2) {
            int y = deck + (int)round(tilt * (x - 15) / 12.) - (x == 2 || x == 28 ? 2 : 0);
            block(PLUM, x, y, 2, 2);
        }
        for (int x : new int[]{7, 22}) {
            int y = deck + 2 + (int)round(tilt * (x - 15) / 12.);
            block(GOLD, x - 1, y, 4, 4);
            block(PLUM, x + (t / 2) % 2, y + 1, 1, 2);
        }
    }
    private void breakTime(boolean reading) {
        int sip = reading ? 0 : (int)round(8 * max(0, sin((t - 14) * .1)));
        int top = 13 + (sip > 5 ? 1 : 0);
        block(SHADE, 3, top, 3, 14);
        block(CLAY, 5, top, 16, 14);
        for (int x : new int[]{4, 8, 15, 19}) block(CLAY, x, top + 14, 2, 18 - top);
        block(SHADE, 0, 18, 2, 4);
        block(CLAY, 1, 18, 4, 4);
        block(CLAY, 20, 18, 4, 4);
        for (int x : new int[]{7, 17}) {
            int gaze = reading ? (t / 11) % 2 : 0;
            if (sip >= 7 || t % 76 > 72) block(Color.BLACK, x - 1, top + 5, 3, 1);
            else block(Color.BLACK, x + gaze, top + 3, 2, 3);
        }
        if (reading) {
            for (int x : new int[]{3, 14}) {
                block(PLUM, x, 12, 9, 1);
                block(PLUM, x, 13, 2, 6);
                block(PLUM, x + 7, 13, 2, 6);
                block(PLUM, x + 1, 19, 7, 1);
            }
            block(PLUM, 12, 15, 2, 1);
            int page = t % 36;
            block(COVER, 20, 20, 10, 9);
            block(PAPER, 20, 19, 8, 4);
            block(CLAY, 20, 19, 5, 2);
            block(CLAY, 29, 21, 2, 5);
            if (page < 12) block(PAPER, 27 - page / 2, 18 - (int)(3 * sin(page * PI / 12)), 2, 5);
        } else {
            int x = 24 - sip, y = 16 + sip / 2;
            block(CUP, x - 2, y + 1, 3, 1);
            block(CUP, x - 2, y + 5, 3, 1);
            block(CUP, x, y, 7, 7);
            block(SCREEN, x + 1, y, 5, 1);
            block(CLAY, x - 3, y + 2, 3, 3);
            for (int i = 0; i < 2; i++) block(PAPER, x + 2 + i * 3, y - 2 - (t / 3 + i * 3) % 6, 1, 2);
        }
    }
    private void terminal() {
        if (t < 28) { think(); return; }
        if (t >= 163) {
            for (int i = 0; i < 5; i++) block(ACCENTS[i], 4 + i * 5, (t - 163 + i * 4) % 12, 2, 2);
            return;
        }
        int y = 20 + max(0, 7 - (t - 28)) + max(0, t - 154);
        block(CASE, 7, y, 18, 10);
        block(SCREEN, 8, y + 1, 16, 8);
        block(CASE, 5, y + 10, 22, 2);
        if (t < 128) {
            int typed = (t - 28) % 25;
            for (int i = 0; i < 3; i++) {
                block(i == 1 ? MINT : BLUE, 10 + i % 2 * 2, y + 2 + i * 2,
                        Math.clamp((typed - i * 6) * 2, 0, 11 - i * 2), 1);
            }
            int tap = (t / 2) % 2;
            block(SHADE, 3, y + 5 + tap, 4, 3);
            block(SHADE, 25, y + 6 - tap, 4, 3);
        } else {
            for (int i = 0; i < 3; i++) block(MINT, 11 + i, y + 4 + i, 2, 2);
            for (int i = 0; i < 5; i++) block(MINT, 14 + i, y + 6 - i, 2, 2);
        }
    }
}
