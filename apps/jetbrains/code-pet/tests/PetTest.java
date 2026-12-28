package dev.let.codepet;

import java.awt.Container;
import java.awt.event.MouseEvent;
import java.awt.image.BufferedImage;
import java.util.Arrays;
import java.util.EnumSet;
import java.util.Random;
import java.util.concurrent.atomic.AtomicReference;
import javax.swing.JButton;
import javax.swing.JLayeredPane;
import javax.swing.JPanel;
import static dev.let.codepet.Pet.Action.*;

public class PetTest {
    private static void mouse(Pet pet, int type, int x, int y, int button) {
        pet.dispatchEvent(new MouseEvent(pet, type, 0, 0, x, y, 1, false, button));
    }
    private static JButton find(Container parent, String text) {
        for (var c : parent.getComponents()) {
            if (c instanceof JButton b && b.getText().equals(text)) return b;
            if (c instanceof Container child) {
                JButton b = find(child, text);
                if (b != null) return b;
            }
        }
        return null;
    }
    private static int frame(Pet.Action action, int tick) {
        var image = new BufferedImage(64, 64, BufferedImage.TYPE_INT_ARGB);
        var g = image.createGraphics();
        Species.PENGUIN.draw(g, 64, 0, action, tick, false);
        g.dispose();
        assert image.getRGB(0, 0) == 0 && image.getRGB(32, 34) != 0;
        return Arrays.hashCode(image.getRGB(0, 0, 64, 64, null, 0, 64));
    }
    private static BufferedImage pose(Pet.Action action, int tick) {
        var image = new BufferedImage(128, 128, BufferedImage.TYPE_INT_ARGB);
        var painter = image.createGraphics();
        Species.PENGUIN.draw(painter, 128, 0, action, tick, false);
        painter.dispose();
        return image;
    }
    private static void gait(Pet.Action action) {
        int ticks = Pet.stepTicks(action);
        for (int tick = 0; tick < ticks; tick++) {
            var image = pose(action, tick);
            int advance = Math.round(tick * Pet.stepLength(action) / (float) ticks);
            // Right foot stays planted as the pet advances. The other clears the floor.
            int toe = 127;
            while (toe > 0 && image.getRGB(toe, 121) != 0xfff1bf00) toe--;
            assert Math.abs(toe + advance - (98 + Pet.stepLength(action) / 2)) <= 1 : toe;
            if (tick == ticks / 2) assert image.getRGB(49, 121) == 0;
        }
    }
    public static void run() {
        var tux = pose(IDLE, 0);
        assert tux.getRGB(64, 15) == 0xff000000;
        assert tux.getRGB(60, 42) == 0xfff1bf00;
        assert tux.getRGB(64, 80) == 0xffffffff;
        assert tux.getRGB(49, 119) == 0xfff1bf00 && tux.getRGB(79, 119) == 0xfff1bf00;
        assert tux.getRGB(64, 119) == 0;
        gait(WALK);
        gait(RUN);
        assert frame(CODE, 18) != frame(CODE, 44);
        assert frame(CODE, 44) != frame(CODE, 52);
        assert frame(CODE, 150) != frame(CODE, 186);
        var pane = new JLayeredPane();
        pane.setSize(520, 360);
        var bar = new JPanel();
        bar.setBounds(0, 340, 520, 20);
        pane.add(bar);
        var saved = new AtomicReference<>("penguin");
        var home = new Habitat(56, saved.get(), saved::set);
        home.attach(pane, bar);
        try {
            assert home.pets().size() == 1 && home.running();
            var pet = home.pets().getFirst();
            assert pet.getY() == 284;
            mouse(pet, MouseEvent.MOUSE_PRESSED, 15, 15, 1);
            mouse(pet, MouseEvent.MOUSE_DRAGGED, 950, -150, 0);
            assert pet.getX() == 464 && pet.getY() == 119 && pet.action() == HELD;
            mouse(pet, MouseEvent.MOUSE_RELEASED, 15, 15, 1);
            for (int i = 0; i < 28; i++) pet.step();
            assert pet.getY() == 284 && pet.action() == IDLE;
            mouse(pet, MouseEvent.MOUSE_PRESSED, 18, 18, 1);
            mouse(pet, MouseEvent.MOUSE_RELEASED, 18, 18, 1);
            for (int i = 0; i < 420; i++) pet.step();
            assert pet.sleeping();
            find(new PetMenu(home, () -> {}), "Wake").doClick(0);
            assert pet.action() == WAVE;
            find(new PetMenu(home, () -> {}), "Coffee").doClick(0);
            assert pet.action() == COFFEE;
            find(new PetMenu(home, () -> {}), "Vibe code").doClick(0);
            assert pet.action() == CODE;
            for (int i = 0; i < Pet.CODE_TICKS; i++) pet.step();
            assert pet.action() == IDLE;
            pet.settle(0);
            find(new PetMenu(home, () -> {}), "Slide").doClick(0);
            assert pet.action() == SLIDE;
            for (int i = 0; i < Pet.SLIDE_TICKS; i++) {
                int before = pet.getX();
                pet.step();
                assert pet.getX() >= before && pet.getX() <= home.right();
            }
            assert pet.getX() == 6 * home.size && pet.action() == IDLE;
            assert pose(SLIDE, 30).getRGB(64, 15) == 0;
            assert pose(SLIDE, 30).getRGB(64, 100) != 0;
            for (int start : new int[]{0, home.right()}) {
                pet.settle(start);
                find(new PetMenu(home, () -> {}), "Pizza").doClick(0);
                assert pet.action() == PIZZA;
                for (int i = 1; i <= Delivery.TICKS; i++) {
                    pet.step();
                    assert pane.getComponentCount() == (Delivery.visiting(i) ? 3 : 2);
                    if (Delivery.visiting(i)) {
                        var visitor = (Delivery)pane.getComponent(0);
                        assert !visitor.contains(80, 30);
                        assert visitor.getX() >= 0 && visitor.getX() + visitor.getWidth() <= pane.getWidth();
                        var canvas = new BufferedImage(224, 56, BufferedImage.TYPE_INT_ARGB);
                        var g = canvas.createGraphics();
                        visitor.paint(g);
                        g.dispose();
                    }
                }
                assert pet.action() == IDLE && home.pets().size() == 1;
            }
            pet.pizza();
            for (int i = 0; i < 80; i++) pet.step();
            mouse(pet, MouseEvent.MOUSE_PRESSED, 15, 15, 1);
            mouse(pet, MouseEvent.MOUSE_DRAGGED, 15, -20, 0);
            assert pet.action() == HELD && pane.getComponentCount() == 2;
            mouse(pet, MouseEvent.MOUSE_RELEASED, 15, 15, 1);
            assert frame(PIZZA, 22) != frame(PIZZA, 38);
            assert frame(PIZZA, 143) != frame(PIZZA, 159);
            pet.recall(); pet.step();
            assert pet.getX() == 232 && pet.getY() < 284;
            var other = new Pet(home, Species.PENGUIN, 2, new Random(17));
            other.settle(200);
            var seen = EnumSet.noneOf(Pet.Action.class);
            for (int i = 0; i < 20000; i++) {
                other.step();
                assert other.getX() >= 0 && other.getX() <= 464;
                assert other.getY() >= 0 && other.getY() <= 284;
                seen.add(other.action());
            }
            assert seen.equals(EnumSet.complementOf(EnumSet.of(HELD))) : seen;
            for (Pet.Action action : Pet.Action.values()) frame(action, 0);
            assert frame(COFFEE, 42) != frame(COFFEE, 63);
            assert frame(WALK, 2) != frame(WALK, 10);
            assert frame(SLEEP, 33) != frame(SLEEP, 43);
            for (int i = 1; i < Habitat.LIMIT; i++)
                find(new PetMenu(home, () -> {}), "+ Add Tux").doClick(0);
            assert home.pets().size() == Habitat.LIMIT;
            assert !find(new PetMenu(home, () -> {}), "+ Add Tux").isEnabled();
            pet.pizza();
            for (int i = 0; i < 100; i++) pet.step();
            find(new PetMenu(home, () -> {}), "Remove").doClick(0);
            assert pane.getComponentCount() == Habitat.LIMIT;
            assert !home.pets().contains(pet) && pet.getParent() == null;
            var restored = new Habitat(56, saved.get(), s -> {});
            assert restored.pets().size() == Habitat.LIMIT - 1;
            assert restored.pets().getFirst().slot == 1;
            for (Pet p : home.pets()) home.remove(p);
            assert !home.running();
            assert new Habitat(56, saved.get(), s -> {}).pets().isEmpty();
            home.add(Species.PENGUIN);
            assert home.running();
        } finally { home.detach(); }
        assert !home.running() && pane.getComponentCount() == 1;
    }
}
