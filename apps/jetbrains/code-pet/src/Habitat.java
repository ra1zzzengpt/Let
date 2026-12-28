package dev.let.codepet;

import java.awt.Rectangle;
import java.awt.event.ComponentAdapter;
import java.awt.event.ComponentEvent;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.function.Consumer;
import javax.swing.JComponent;
import javax.swing.JLayeredPane;
import javax.swing.SwingUtilities;
import javax.swing.Timer;

/** One lightweight animation clock per visible IDE frame, shared by all its pets. */
final class Habitat {
    static final int LIMIT = 5;
    final int size;
    private final List<Pet> pets = new ArrayList<>();
    private final Consumer<String> save;
    private final Timer timer = new Timer(40, e -> pets.forEach(Pet::step));
    private final ComponentAdapter resize = new ComponentAdapter() {
        @Override public void componentMoved(ComponentEvent e) { fit(); }
        @Override public void componentResized(ComponentEvent e) { fit(); }
    };
    private JLayeredPane pane;
    private JComponent bar;
    private int floor;
    private boolean reactions = true;
    private Consumer<Boolean> saveReactions = enabled -> {};

    Habitat(int size, String saved, Consumer<String> save) {
        this.size = size;
        this.save = save;
        String[] keys = saved.split(",", -1);
        for (int i = 0; i < Math.min(LIMIT, keys.length); i++) {
            for (Species species : Species.values()) {
                if (keys[i].equals(species.key) || species == Species.CODEX && keys[i].equals("byte")) pets.add(new Pet(this, species, i, new Random()));
            }
        }
    }
    List<Pet> pets() { return List.copyOf(pets); }
    boolean running() { return timer.isRunning(); }
    int right() { return pane == null ? 0 : Math.max(0, pane.getWidth() - size); }
    int floor() { return floor; }
    void configureReactions(boolean enabled, Consumer<Boolean> persist) {
        reactions = enabled;
        saveReactions = persist;
    }
    boolean reactions() { return reactions; }
    void setReactions(boolean enabled) {
        reactions = enabled;
        if (!enabled) pets.forEach(Pet::clearReaction);
        saveReactions.accept(enabled);
    }
    void react(Signal signal) {
        if (reactions && pane != null) pets.forEach(pet -> pet.react(signal));
    }
    void raise(Pet pet) { pane.moveToFront(pet); }

    private void changed() {
        String[] keys = new String[LIMIT];
        java.util.Arrays.fill(keys, "");
        for (Pet pet : pets) keys[pet.slot] = pet.species.key;
        save.accept(String.join(",", keys));
        if (pane != null && !pets.isEmpty()) timer.start();
        else timer.stop();
    }
    void add(Species species) {
        if (pets.size() >= LIMIT) return;
        boolean[] occupied = new boolean[LIMIT];
        for (Pet pet : pets) occupied[pet.slot] = true;
        int slot = 0;
        while (occupied[slot]) slot++;
        Pet pet = new Pet(this, species, slot, new Random());
        pets.add(pet);
        if (pane != null) {
            pane.add(pet, JLayeredPane.PALETTE_LAYER);
            pet.settle(destination(pet, new Random()));
        }
        changed();
    }
    void remove(Pet pet) {
        if (!pets.remove(pet)) return;
        if (pane != null) unmount(pet);
        changed();
    }
    private void unmount(Pet pet) {
        pet.clearReaction();
        pet.dismissCourier();
        Rectangle old = pet.getBounds();
        pane.remove(pet);
        pane.repaint(old);
    }
    int destination(Pet mover, Random random) {
        int best = 0, clearance = -1;
        for (int i = 0; i < 16; i++) {
            int candidate = random.nextInt(right() + 1);
            int space = Math.abs(candidate - mover.getX());
            for (Pet other : pets) {
                if (other != mover) space = Math.min(space, Math.abs(candidate - other.target()));
            }
            if (space >= size * 2) return candidate;
            if (space > clearance) { best = candidate; clearance = space; }
        }
        return best;
    }
    private void fit() {
        if (pane == null) return;
        int top = SwingUtilities.convertPoint(bar, 0, 0, pane).y;
        floor = Math.max(0, Math.min(top, pane.getHeight()) - size);
        pets.forEach(Pet::fit);
    }
    void attach(JLayeredPane target, JComponent statusBar) {
        if (pane == target && bar == statusBar) return;
        detach();
        pane = target;
        bar = statusBar;
        pane.addComponentListener(resize);
        bar.addComponentListener(resize);
        fit();
        for (int i = 0; i < pets.size(); i++) {
            Pet pet = pets.get(i);
            pane.add(pet, JLayeredPane.PALETTE_LAYER);
            pet.settle(right() * (i + 1) / (pets.size() + 1));
        }
        if (!pets.isEmpty()) timer.start();
    }
    void detach() {
        timer.stop();
        if (pane == null) return;
        pane.removeComponentListener(resize);
        bar.removeComponentListener(resize);
        pets.forEach(this::unmount);
        pane = null;
        bar = null;
    }
}
