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
    private static BufferedImage cloud(Pet.Action action, int tick, boolean left) {
        var image = new BufferedImage(128, 128, BufferedImage.TYPE_INT_ARGB);
        var g = image.createGraphics();
        Species.CODEX.draw(g, 128, 1, action, tick, left);
        g.dispose();
        assert image.getRGB(0, 0) == 0 && image.getRGB(64, 64) != 0;
        return image;
    }
    private static void mixedRoster() {
        var saved = new AtomicReference<>("penguin");
        var home = new Habitat(56, saved.get(), saved::set);
        find(new PetMenu(home, () -> {}), "+ Add Codex").doClick(0);
        assert saved.get().equals("penguin,codex,,,");
        // 2.4/2.5 rosters upgrade without losing or moving their old Byte.
        var restored = new Habitat(56, "penguin,byte,,,", saved::set);
        assert restored.pets().getFirst().species == Species.PENGUIN;
        var bot = restored.pets().getLast();
        assert bot.species == Species.CODEX && bot.slot == 1;
        find(new PetMenu(restored, () -> {}), "Turbo").doClick(0);
        assert bot.action() == SLIDE;
        find(new PetMenu(restored, () -> {}), "Charge").doClick(0);
        assert bot.action() == COFFEE;
        restored.remove(restored.pets().getFirst());
        assert saved.get().equals(",codex,,,");
        for (Pet.Action action : Pet.Action.values()) {
            cloud(action, 0, false);
            cloud(action, 22, true);
        }
        // The celebratory checkmark must stay readable in both directions.
        for (boolean left : new boolean[]{true, false}) {
            assert pixels(cloud(CODE, 95, left), 0xffff7387) > 160;
            assert cloud(IDLE, 0, left).getRGB(80, 85) == 0xffffffff;
            var success = cloud(CODE, 160, left);
            int minX = 128, maxX = 0, topLeft = 128, topRight = 128;
            for (int y = 52; y < 98; y++) {
                for (int x = 35; x < 93; x++) {
                    if (success.getRGB(x, y) != 0xff6df5ca) continue;
                    minX = Math.min(minX, x);
                    maxX = Math.max(maxX, x);
                    if (x < 60) topLeft = Math.min(topLeft, y);
                    if (x > 69) topRight = Math.min(topRight, y);
                }
            }
            assert maxX - minX > 30 && topLeft < 82 && topRight < topLeft;
        }
    }
    private static void clawd() {
        var image = new BufferedImage(16, 16, BufferedImage.TYPE_INT_ARGB);
        var g = image.createGraphics();
        Species.CLAWD.draw(g, 16, 0, IDLE, 0, false);
        g.dispose();
        String[] source = {
            "..############..", "..############..", "..##o######o##..", "..##o######o##..",
            "..############..", "################", "################", "..############..",
            "...#.#....#.#...", "...#.#....#.#..."
        };
        for (int y = 0; y < 16; y++) {
            for (int x = 0; x < 16; x++) {
                char pixel = y < 6 ? '.' : source[y - 6].charAt(x);
                int expected = pixel == '#' ? 0xffd87757 : pixel == 'o' ? 0xff000000 : 0;
                assert image.getRGB(x, y) == expected : x + "," + y;
            }
        }
        var saved = new AtomicReference<>("penguin,codex,,,");
        var home = new Habitat(56, saved.get(), saved::set);
        var menu = new PetMenu(home, () -> {});
        assert find(menu, "Juggle") == null;
        find(menu, "+ Add Clawd").doClick(0);
        assert saved.get().equals("penguin,codex,clawd,,");
        var restored = new Habitat(56, saved.get(), saved::set);
        var pet = restored.pets().getLast();
        assert pet.species == Species.CLAWD && pet.slot == 2;
        find(new PetMenu(restored, () -> {}), "Juggle").doClick(0);
        assert pet.action() == JUGGLE;
        for (int i = 0; i < 120; i++) pet.step();
        assert pet.action() == IDLE;
        var autonomous = new Pet(home, Species.CLAWD, 0, new Random(17));
        for (int i = 0; i < 20000 && autonomous.action() != JUGGLE; i++) autonomous.step();
        assert autonomous.action() == JUGGLE;
        restored.remove(pet);
        assert saved.get().equals("penguin,codex,,,");
    }
    private static int pixels(BufferedImage image, int color) {
        int count = 0;
        for (int y = 0; y < image.getHeight(); y++)
            for (int x = 0; x < image.getWidth(); x++) if (image.getRGB(x, y) == color) count++;
        return count;
    }
    private static void visitors() {
        var pane = new JLayeredPane();
        pane.setSize(1460, 420);
        var bar = new JPanel();
        bar.setBounds(0, 400, 1460, 20);
        pane.add(bar);
        for (Species species : Species.values()) {
            var home = new Habitat(56, species.key, s -> {});
            home.attach(pane, bar);
            try {
                var pet = home.pets().getFirst();
                for (boolean fromLeft : new boolean[]{true, false}) {
                    pet.settle(fromLeft ? home.right() : 0);
                    pet.pizza();
                    int first = -1;
                    for (int t = 1; t <= Delivery.TICKS; t++) {
                        pet.step();
                        if (!Delivery.visiting(t)) { assert pane.getComponentCount() == 2; continue; }
                        var visitor = (Delivery)pane.getComponent(0);
                        if (visitor.getWidth() == 0) continue;
                        var image = new BufferedImage(visitor.getWidth(), 56, BufferedImage.TYPE_INT_ARGB);
                        var g = image.createGraphics();
                        visitor.paint(g);
                        g.dispose();
                        if (first < 0 && pixels(image, 0xffe9433a) > 0) {
                            first = t;
                            assert fromLeft ? visitor.getX() == 0 : visitor.getX() + visitor.getWidth() == pane.getWidth();
                        }
                        if (t == 125) {
                            int body = switch (species) {
                                case PENGUIN -> 0xfff1bf00;
                                case CLAWD -> 0xffd87757;
                                case CODEX -> 0xff86a8ff;
                                case DEEPSEEK -> 0xff4d6bfe;
                            };
                            assert pixels(image, body) > 15 : species;
                            assert pixels(image, 0xffe9433a) > 25;
                        }
                    }
                    assert first > 0 && first < 62;
                }
            } finally { home.detach(); }
        }
    }
    private static void codingRate(Habitat home) {
        for (Species species : Species.values()) {
            int coding = 0;
            for (int roll = 0; roll < 100; roll++) {
                int choice = roll;
                var pet = new Pet(home, species, 0, new Random(0) {
                    @Override public int nextInt(int bound) { return bound == 100 ? choice : super.nextInt(bound); }
                });
                pet.coffee();
                for (int t = 0; t < 138; t++) pet.step();
                if (pet.action() == CODE) coding++;
            }
            assert coding == (species == Species.CLAWD ? 15 : 10);
        }
    }
    private static void tricks() {
        var pane = new JLayeredPane();
        pane.setSize(850, 360);
        var bar = new JPanel();
        bar.setBounds(0, 340, 850, 20);
        pane.add(bar);
        var home = new Habitat(56, "clawd", s -> {});
        home.attach(pane, bar);
        try {
            var pet = home.pets().getFirst();
            codingRate(home);
            var tools = new PetMenu(home, () -> {});
            for (Pet.Action action : new Pet.Action[]{FLY, SKATE, READ, SQUINT, COFFEE}) {
                for (boolean left : new boolean[]{false, true}) {
                    int start = left ? home.right() : 0;
                    pet.settle(start);
                    var label = action.name().toLowerCase(java.util.Locale.ROOT);
                    find(tools, Character.toUpperCase(label.charAt(0)) + label.substring(1)).doClick(0);
                    assert pet.action() == action;
                    int highest = home.floor();
                    for (int t = 0; t < 150 && pet.action() == action; t++) {
                        var frame = new BufferedImage(56, 56, BufferedImage.TYPE_INT_ARGB);
                        var g = frame.createGraphics();
                        pet.paint(g);
                        g.dispose();
                        assert pixels(frame, 0xffd87757) > 200;
                        highest = Math.min(highest, pet.getY());
                        pet.step();
                    }
                    if (action == SKATE || action == FLY) {
                        assert highest <= home.floor() - home.size && pet.getX() != start;
                        assert pet.getY() == home.floor() && pet.action() == IDLE;
                    }
                }
            }
        } finally { home.detach(); }
    }
    private static BufferedImage whale(Pet.Action action, int tick, boolean left) {
        var image = new BufferedImage(80, 80, BufferedImage.TYPE_INT_ARGB);
        var g = image.createGraphics();
        g.translate(8, 8);
        Species.DEEPSEEK.draw(g, 64, 0, action, tick, left);
        g.dispose();
        var sprite = image.getSubimage(8, 8, 64, 64);
        int body = pixels(sprite, 0xff4d6bfe);
        assert body > 350 && body == pixels(image, 0xff4d6bfe) : action + " at " + tick;
        return image;
    }
    private static void deepSeek() {
        var saved = new AtomicReference<>("penguin,codex,clawd,,");
        var roster = new Habitat(56, saved.get(), saved::set);
        var menu = new PetMenu(roster, () -> {});
        assert find(menu, "Dive") == null && find(menu, "Spout") == null;
        find(menu, "+ Add DeepSeek").doClick(0);
        assert saved.get().equals("penguin,codex,clawd,deepseek,");
        var home = new Habitat(56, saved.get(), saved::set);
        var pet = home.pets().getLast();
        assert pet.species == Species.DEEPSEEK && pet.slot == 3;
        var pane = new JLayeredPane();
        pane.setSize(700, 360);
        var bar = new JPanel();
        bar.setBounds(0, 340, 700, 20);
        pane.add(bar);
        home.attach(pane, bar);
        try {
            var tools = new PetMenu(home, () -> {});
            for (boolean left : new boolean[]{true, false}) {
                int start = left ? home.right() : 0;
                pet.settle(start);
                find(tools, "Dive").doClick(0);
                int highest = home.floor();
                for (int i = 0; i < Pet.SLIDE_TICKS; i++) {
                    assert pet.action() == SLIDE;
                    whale(SLIDE, i, left);
                    pet.step();
                    highest = Math.min(highest, pet.getY());
                }
                assert pet.action() == IDLE && pet.getY() == home.floor();
                assert highest < home.floor() - home.size && Math.abs(start - pet.getX()) == 6 * home.size;
                find(tools, "Spout").doClick(0);
                assert pet.action() == SPOUT && pixels(whale(SPOUT, 40, left), 0xffff729c) > 20;
                for (int i = 0; i < 100; i++) pet.step();
                assert pet.action() == IDLE;
                find(tools, "Sonar").doClick(0);
                assert pet.action() == SONAR && pixels(whale(SONAR, 78, left), 0xffffd355) > 30;
                for (int i = 0; i < 125; i++) pet.step();
                assert pet.action() == IDLE;
                assert pixels(whale(CODE, 162, left), 0xff57f1ae) > 40;
                for (Pet.Action action : Pet.Action.values()) whale(action, 0, left);
                for (int tick = 0; tick < 40; tick++) whale(RUN, tick, left);
            }
            var seen = EnumSet.noneOf(Pet.Action.class);
            var automatic = new Pet(home, Species.DEEPSEEK, 4, new Random(28));
            for (int i = 0; i < 12000; i++) { automatic.step(); seen.add(automatic.action()); }
            assert seen.containsAll(EnumSet.of(SPOUT, SONAR, SLIDE, CODE, PIZZA));
            home.remove(pet);
            assert saved.get().equals("penguin,codex,clawd,,");
        } finally { home.detach(); }
    }
    private static void reactions() {
        var pane = new JLayeredPane();
        pane.setSize(520, 360);
        var bar = new JPanel();
        bar.setBounds(0, 340, 520, 20);
        pane.add(bar);
        var home = new Habitat(56, "penguin,codex,clawd,deepseek", ignored -> {});
        var enabled = new AtomicReference<>(true);
        home.configureReactions(true, enabled::set);
        home.attach(pane, bar);
        var pets = home.pets();
        try {
            pets.forEach(Pet::coffee);
            for (var signal : Signal.values()) {
                home.react(signal);
                assert pane.getComponentCount() == 9;
                for (int i = 0; i < 4; i++) {
                    var bubble = (Reaction)pane.getComponent(i);
                    assert !bubble.contains(20, 10) && bubble.signal() == signal;
                }
                for (int i = 0; i < 62; i++) {
                    pets.forEach(Pet::step);
                    if (i == 6) {
                        for (var pet : pets) assert (pet.getY() < home.floor()) == (signal.mood == Signal.Mood.HAPPY);
                        var frame = new BufferedImage(520, 360, BufferedImage.TYPE_INT_ARGB);
                        var g = frame.createGraphics();
                        pane.paint(g);
                        g.dispose();
                        int accent = switch (signal.mood) {
                            case BUSY -> 0xff74dfff;
                            case SAD -> 0xffff7587;
                            case HAPPY -> signal == Signal.COMMITTED ? 0xffff82bf : 0xff62f2ad;
                        };
                        assert pixels(frame, accent) > 120 : signal;
                    }
                }
                assert pane.getComponentCount() == 5;
                for (var pet : pets) assert pet.getY() == home.floor() && pet.action() == COFFEE;
            }
            var tux = pets.getFirst();
            tux.toggleSleep();
            home.react(Signal.RUN);
            home.react(Signal.EXIT_ERROR);
            assert pane.getComponentCount() == 8;
            for (int i = 0; i < 12; i++) pets.forEach(Pet::step);
            assert ((Reaction)pane.getComponent(0)).signal() == Signal.EXIT_ERROR;
            assert tux.sleeping();
            var menu = new PetMenu(home, () -> {});
            var toggle = (javax.swing.JCheckBox)Arrays.stream(((Container)menu.getComponent(0)).getComponents())
                    .filter(c -> c instanceof javax.swing.JCheckBox).findFirst().orElseThrow();
            toggle.doClick(0);
            home.react(Signal.COMMITTED);
            assert !enabled.get() && pane.getComponentCount() == 5;
            toggle.doClick(0);
            assert enabled.get();
            var clawd = pets.get(2);
            clawd.fly();
            for (int i = 0; i < Pet.FLIGHT_TICKS - 1; i++) clawd.step();
            clawd.react(Signal.BUILT);
            clawd.step();
            assert clawd.action() == IDLE && pane.getComponentCount() == 6;
            clawd.pizza();
            for (int i = 0; i < 80; i++) clawd.step();
            clawd.react(Signal.COMMITTED);
            assert pane.getComponentCount() == 7;
            for (int i = 80; i < Delivery.TICKS; i++) clawd.step();
            assert clawd.action() == IDLE && pane.getComponentCount() == 5;
            mouse(clawd, MouseEvent.MOUSE_PRESSED, 15, 15, 1);
            mouse(clawd, MouseEvent.MOUSE_DRAGGED, 15, -20, 0);
            home.react(Signal.BUILT);
            assert clawd.action() == HELD && pane.getComponentCount() == 7;
            home.remove(pets.getLast());
            assert pane.getComponentCount() == 5;
        } finally { home.detach(); }
        home.react(Signal.BUILT);
        assert !home.running() && pane.getComponentCount() == 1;
    }
    public static void run() {
        reactions();
        deepSeek();
        clawd();
        visitors();
        tricks();
        mixedRoster();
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
            assert seen.equals(EnumSet.complementOf(EnumSet.of(HELD, JUGGLE, READ, SKATE, SQUINT, FLY, SONAR, SPOUT))) : seen;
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
