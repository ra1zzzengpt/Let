package dev.let.codepet;

import java.awt.Graphics;
import javax.swing.Icon;
import java.awt.Component;

/** Stable keys are stored in the project's pet slots. */
enum Species {
    PENGUIN("penguin", "Tux"), CODEX("codex", "Codex"), CLAWD("clawd", "Clawd"),
    DEEPSEEK("deepseek", "DeepSeek");

    final String key, label;
    Species(String key, String label) { this.key = key; this.label = label; }

    void draw(Graphics g, int size, int slot, Pet.Action action, int tick, boolean left) {
        switch (this) {
            case PENGUIN -> Penguin.draw(g, size, slot, action, tick, left);
            case CLAWD -> Clawd.draw(g, size, slot, action, tick, left);
            case DEEPSEEK -> DeepSeek.draw(g, size, action, tick, left);
            case CODEX -> Codex.draw(g, size, slot, action, tick, left);
        }
    }
    Icon icon(int size, int slot) {
        return new Icon() {
            @Override public int getIconWidth() { return size; }
            @Override public int getIconHeight() { return size; }
            @Override public void paintIcon(Component c, Graphics g, int x, int y) {
                Graphics copy = g.create(x, y, size, size);
                try { draw(copy, size, slot, Pet.Action.IDLE, 0, false); }
                finally { copy.dispose(); }
            }
        };
    }
}
