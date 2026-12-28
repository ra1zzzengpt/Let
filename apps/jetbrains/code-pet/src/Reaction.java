package dev.let.codepet;

import java.awt.Color;
import java.awt.Graphics;
import java.awt.Graphics2D;
import javax.swing.JComponent;
import javax.swing.JLayeredPane;
import static dev.let.codepet.Pet.Action.*;
import static dev.let.codepet.Signal.Mood.*;
import static java.lang.Math.*;

/** A short, click-through pixel balloon. Ticks come from the pet, not a second timer. */
final class Reaction extends JComponent {
    private static final Color INK = new Color(0x171C30), MINT = new Color(0x62F2AD),
            RED = new Color(0xFF7587), BLUE = new Color(0x74DFFF), GOLD = new Color(0xFFD05C),
            PINK = new Color(0xFF82BF), PAPER = new Color(0xF5F7FF);
    private static final Color[] CONFETTI = {GOLD, MINT, BLUE, PINK};
    private final JLayeredPane pane;
    private Signal signal, pending;
    private int age;

    Reaction(Pet pet, Signal signal) {
        this.signal = signal;
        pane = (JLayeredPane)pet.getParent();
        pane.add(this, JLayeredPane.PALETTE_LAYER, 0);
        follow(pet);
    }
    @Override public boolean contains(int x, int y) { return false; }
    void dismiss() {
        pane.remove(this);
        pane.repaint(getBounds());
    }
    void follow(Pet pet) {
        int size = pet.getWidth();
        int inset = pet.species == Species.CLAWD ? size / 4 : 0;
        setBounds(pet.getX(), max(0, pet.getY() - size / 2 + inset), size, size);
        repaint();
    }
    // Coalesce duplicate notifications. A very short run still gets a visible start,
    // but no long queue of stale reactions accumulates during a burst of builds.
    void accept(Signal next) {
        if (next == signal || next == pending) return;
        if (pending != null && pending.mood != BUSY && next.mood == BUSY) return;
        if (age < 12) pending = next;
        else begin(next);
    }
    private void begin(Signal next) { signal = next; pending = null; age = 0; }
    boolean step() {
        if (++age >= 12 && pending != null) begin(pending);
        return age < (signal.mood == BUSY ? 45 : 62);
    }
    Signal signal() { return signal; }
    int lift(int size) {
        if (signal.mood != HAPPY || age >= 32) return 0;
        double p = (age % 16) / 16.;
        return (int)round(size * (age < 16 ? .44 : .22) * 4 * p * (1 - p));
    }
    void pose(Graphics graphics, Pet pet, boolean left) {
        int size = pet.getWidth();
        var g = (Graphics2D)graphics.create();
        try {
            Pet.Action action;
            int tick = age;
            if (signal.mood == SAD) {
                // Flinch, then slump and slowly straighten up again.
                double slump = .23 * min(1, age / 7.) * min(1, (62 - age) / 13.);
                g.translate(size * .04 * sin(age * 1.6) * max(0, 1 - age / 22.), size * slump);
                g.scale(1, 1 - slump);
                action = switch (pet.species) {
                    case CLAWD -> SQUINT;
                    case CODEX -> CODE;
                    default -> LOOK;
                };
                if (pet.species == Species.CODEX) tick = 88 + age % 26;
            } else if (signal.mood == HAPPY) {
                action = age < 32 ? JUMP : WAVE;
                if (age >= 32) tick -= 32;
                if (pet.species == Species.CODEX) { action = CODE; tick = 160 + age % 36; }
            } else if (signal == Signal.BUILDING) {
                action = CODE;
                tick = 42 + age;
            } else action = signal == Signal.DEBUG ? LOOK : RUN;
            pet.species.draw(g, size, pet.slot, action, tick, left);
        } finally { g.dispose(); }
    }
    @Override protected void paintComponent(Graphics graphics) {
        var g = (Graphics2D)graphics.create();
        try {
            g.scale(getWidth() / 32., getWidth() / 32.);
            Color accent = signal.mood == SAD ? RED : signal.mood == BUSY ? BLUE : signal == Signal.COMMITTED ? PINK : MINT;
            g.setColor(INK);
            g.fillRoundRect(4, 0, 24, 13, 5, 5);
            g.fillRect(14, 12, 4, 2);
            g.fillRect(15, 14, 2, 1);
            g.setColor(accent);
            g.drawRoundRect(4, 0, 24, 13, 5, 5);
            g.setColor(PAPER);
            switch (signal.kind) {
                case BUILD -> { // hammer
                    g.fillRect(8, 3, 6, 3); g.fillRect(7, 4, 2, 3); g.fillRect(10, 6, 2, 5);
                }
                case RUN -> {
                    for (int i = -3; i <= 3; i++) g.fillRect(8, 6 + i, 7 - 2 * abs(i), 1);
                }
                case DEBUG -> {
                    g.fillRect(9, 4, 5, 6);
                    for (int i = 0; i < 3; i++) g.fillRect(7, 5 + 2 * i, 9, 1);
                    g.fillRect(8, 2, 2, 2); g.fillRect(13, 2, 2, 2);
                    g.setColor(INK); g.fillRect(11, 6, 1, 4);
                }
                case COMMIT -> {
                    g.fillRect(6, 6, 10, 2); g.fillRect(8, 4, 6, 6);
                    g.setColor(INK); g.fillRect(10, 6, 2, 2);
                }
            }
            g.setColor(accent);
            switch (signal.mood) {
                case BUSY -> {
                    for (int i = 0; i < 3; i++) g.fillRect(17 + 3 * i, i == age / 4 % 3 ? 5 : 7, 2, 2);
                }
                case SAD -> {
                    for (int i = 0; i < 6; i++) {
                        g.fillRect(18 + i, 4 + i, 2, 2); g.fillRect(23 - i, 4 + i, 2, 2);
                    }
                    g.setColor(BLUE);
                    int y = 16 + age / 2 % 12;
                    g.fillRect(29, y, 1, 3); g.fillRect(28, y + 2, 3, 2);
                }
                case HAPPY -> {
                    if (signal == Signal.COMMITTED) {
                        g.fillRect(17, 4, 3, 3); g.fillRect(22, 4, 3, 3);
                        for (int i = 0; i < 4; i++) g.fillRect(17 + i, 6 + i, 8 - 2 * i, 1);
                    } else {
                        for (int i = 0; i < 3; i++) g.fillRect(17 + i, 6 + i, 2, 2);
                        for (int i = 0; i < 6; i++) g.fillRect(19 + i, 8 - i, 2, 2);
                    }
                    for (int i = 0; i < 8; i++) {
                        g.setColor(CONFETTI[i % 4]);
                        int x = (i % 2 == 0 ? 2 : 28) + (int)round(1.5 * sin(i + age * .28));
                        g.fillRect(x, (age + 7 * i) % 30, 2, 2);
                    }
                }
            }
        } finally { g.dispose(); }
    }
}
