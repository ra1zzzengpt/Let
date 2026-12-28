package dev.let.codepet;

import java.awt.Cursor;
import java.awt.Graphics;
import java.awt.Point;
import java.awt.event.MouseAdapter;
import java.awt.event.MouseEvent;
import java.util.Random;
import javax.swing.JComponent;
import javax.swing.SwingUtilities;

/** Motion is measured in logical pixels at 25 steps/second. No editor input is observed. */
final class Pet extends JComponent {
    enum Action { IDLE, LOOK, WALK, RUN, SLIDE, FLY, SKATE, READ, SQUINT, SONAR, SPOUT, PIZZA, WAVE, JUGGLE, COFFEE, CODE, SLEEP, JUMP, HELD, LAND }

    // A planted foot moves back this far in sprite coordinates while the pet advances.
    static int stepTicks(Action action) { return action == Action.RUN ? 5 : 8; }
    static int stepLength(Action action) { return action == Action.RUN ? 28 : 22; }
    static final int CODE_TICKS = 200, SLIDE_TICKS = 70, FLIGHT_TICKS = 105, SKATE_TICKS = 85;

    final Species species;
    final int slot;
    private final Habitat home;
    private final Random random;
    private Point grab;
    private double x, y, velocity, launchX;
    private Delivery courier;
    private Reaction reaction;
    private int destination, duration;
    private boolean left, napping;
    private Action action;
    private int age;

    Pet(Habitat home, Species species, int slot, Random random) {
        this.home = home;
        this.species = species;
        this.slot = slot;
        this.random = random;
        setSize(home.size, home.size);
        setCursor(Cursor.getPredefinedCursor(Cursor.HAND_CURSOR));
        start(Action.IDLE, random.nextInt(35, 100));
        MouseAdapter mouse = new MouseAdapter() {
            @Override public void mousePressed(MouseEvent e) {
                if (SwingUtilities.isRightMouseButton(e)) hop();
                else if (SwingUtilities.isLeftMouseButton(e)) grab = e.getPoint();
            }
            @Override public void mouseDragged(MouseEvent e) {
                if (grab == null) return;
                if (action != Action.HELD) {
                    if (grab.distance(e.getPoint()) < 4) return;
                    napping = false;
                    start(Action.HELD, 0);
                    home.raise(Pet.this);
                }
                int dx = e.getX() - grab.x;
                if (dx != 0) left = dx < 0;
                place(getX() + dx, getY() + e.getY() - grab.y);
            }
            @Override public void mouseReleased(MouseEvent e) {
                if (grab == null || !SwingUtilities.isLeftMouseButton(e)) return;
                grab = null;
                if (action == Action.HELD) {
                    velocity = 0;
                    start(Action.JUMP, 0);
                } else toggleSleep();
            }
        };
        addMouseListener(mouse);
        addMouseMotionListener(mouse);
    }

    Action action() { return action; }
    boolean sleeping() { return action == Action.SLEEP; }
    int target() { return traveling() || cruising() ? destination : getX(); }
    private boolean cruising() { return action == Action.SLIDE || action == Action.FLY || action == Action.SKATE; }
    private boolean traveling() { return action == Action.WALK || action == Action.RUN; }

    void react(Signal signal) {
        if (napping || grab != null || getParent() == null) return;
        if (reaction == null) reaction = new Reaction(this, signal);
        else reaction.accept(signal);
    }
    // Never freeze a flying pet or separate a courier from its customer.
    private boolean posing() {
        return reaction != null && !cruising() && action != Action.PIZZA && action != Action.JUMP;
    }
    void clearReaction() {
        if (reaction == null) return;
        if (posing()) place(x, home.floor());
        reaction.dismiss();
        reaction = null;
        repaint();
    }
    private void start(Action next, int length) {
        // Keep a newly arrived result visible after a delivery or flight finishes.
        if (next != Action.IDLE && next != Action.LAND) clearReaction();
        if (action == Action.PIZZA) dismissCourier();
        action = next;
        age = 0;
        duration = length;
        repaint();
    }
    private void place(double px, double py) {
        x = Math.clamp(px, 0, home.right());
        y = Math.clamp(py, 0, home.floor());
        setLocation((int) Math.round(x), (int) Math.round(y));
    }
    void fit() {
        destination = Math.min(destination, home.right());
        launchX = Math.min(launchX, home.right());
        place(x, action == Action.HELD || action == Action.JUMP || cruising() ? y : home.floor());
        if (reaction != null) reaction.follow(this);
        if (action == Action.PIZZA) {
            if ((left ? getX() : home.right() - getX()) < home.size) left = getX() > home.right() / 2;
            if (courier != null) courier.follow(this, left, age);
        }
    }
    void settle(int px) {
        clearReaction();
        grab = null;
        place(px, home.floor());
        if (!napping) start(Action.IDLE, random.nextInt(30, 95));
    }
    void recall() {
        settle(home.right() / 2);
        hop();
    }
    private void hop() {
        if (grab != null) return;
        napping = false;
        velocity = -getHeight() * .25;
        start(Action.JUMP, 0);
    }
    void toggleSleep() {
        place(x, home.floor());
        napping = !sleeping();
        if (napping) start(Action.SLEEP, Integer.MAX_VALUE);
        else start(Action.WAVE, 46);
    }
    private void perform(Action next, int length) {
        place(x, home.floor());
        napping = false;
        start(next, length);
    }
    void juggle() { perform(Action.JUGGLE, 120); }
    void coffee() { perform(Action.COFFEE, 138); }
    void code() { perform(Action.CODE, CODE_TICKS); }
    void read() { perform(Action.READ, 135); }
    void squint() { perform(Action.SQUINT, 44); }
    void sonar() { perform(Action.SONAR, 125); }
    void spout() { perform(Action.SPOUT, 100); }
    void pizza() {
        int room = 2 * home.size;
        left = x >= room && home.right() - x >= room ? random.nextBoolean() : x > home.right() / 2.;
        perform(Action.PIZZA, Delivery.TICKS);
    }
    void dismissCourier() {
        if (courier != null) {
            courier.dismiss();
            courier = null;
        }
    }
    void slide() { cruise(Action.SLIDE, SLIDE_TICKS, 6); }
    void fly() { cruise(Action.FLY, FLIGHT_TICKS, 10); }
    void skate() { cruise(Action.SKATE, SKATE_TICKS, 8); }
    private void cruise(Action motion, int ticks, int range) {
        launchX = x;
        left = x > home.right() / 2.0;
        int distance = Math.min(getWidth() * range, left ? getX() : home.right() - getX());
        destination = getX() + (left ? -distance : distance);
        perform(motion, ticks);
    }
    private void cruiseStep() {
        double height = 0;
        if (species == Species.DEEPSEEK && action == Action.SLIDE) {
            double p = DeepSeek.breach(age);
            height = 7 * p * (1 - p);
        } else if (action == Action.FLY) {
            double p = Math.clamp((age - 6.) / (duration - 12), 0, 1);
            height = 2.6 * Math.sin(Math.PI * p) + .22 * Math.sin(4 * Math.PI * p);
        } else if (action == Action.SKATE) {
            double p = Math.clamp((age - 23.) / 38, 0, 1);
            height = 5 * p * (1 - p);
        }
        double progress = glide(age * SLIDE_TICKS / (double)duration);
        place(launchX + (destination - launchX) * progress, home.floor() - height * home.size);
        if (age >= duration) choose();
    }
    static double glide(double age) {
        // Accelerate through the dive, coast, then brake before standing up.
        double p = Math.clamp((age - 4) / 58., 0, 1);
        return p * p * (3 - 2 * p);
    }

    // Pick a destination, not a direction: pause on arrival instead of bouncing off walls.
    private void choose() {
        if (traveling() || action == Action.LAND || action == Action.SLEEP || action == Action.CODE
                || action == Action.PIZZA || cruising() || action == Action.JUGGLE || action == Action.READ
                || action == Action.SPOUT || action == Action.SONAR) {
            start(Action.IDLE, random.nextInt(38, 118));
            return;
        }
        int roll = random.nextInt(100);
        // Clawd trades a few ordinary walks for tricks and a 15% (rather than 10%) coding slot.
        if (species == Species.CLAWD && roll < 20) {
            if (roll < 5) code();
            else if (roll < 10) fly();
            else if (roll < 14) skate();
            else if (roll < 18) read();
            else squint();
        } else if (species == Species.DEEPSEEK && roll >= 9 && roll < 21) {
            if (roll < 15) spout();
            else sonar();
        } else if (roll < 29 && home.right() > 0) {
            destination = home.destination(this, random);
            left = destination < x;
            start(roll < 9 || species == Species.CLAWD && roll < 23 ? Action.RUN : Action.WALK, 0);
        } else if (roll < 39) slide();
        else if (roll < 49) {
            if (action == Action.COFFEE) start(Action.LOOK, 74);
            else coffee();
        } else if (roll < 59) code();
        else if (roll < 67) pizza();
        else if (roll < 74) start(Action.SLEEP, random.nextInt(170, 375));
        else if (roll < 80 && species == Species.CLAWD) juggle();
        else if (roll < 83) start(Action.LOOK, 74);
        else if (roll < 91) start(Action.WAVE, 50);
        else if (roll < 96) hop();
        else start(Action.IDLE, random.nextInt(55, 145));
    }

    void step() {
        if (grab != null && action != Action.HELD) return;
        if (reaction != null) {
            if (!reaction.step()) clearReaction();
            else if (posing()) {
                place(x, home.floor() - reaction.lift(home.size));
                reaction.follow(this);
                repaint();
                return; // resume this exact frame of the previous activity afterwards
            }
        }
        age++;
        if (traveling()) {
            double speed = getWidth() * stepLength(action) / (128.0 * stepTicks(action));
            double distance = destination - x;
            place(x + Math.clamp(distance, -speed, speed), home.floor());
            if (Math.abs(distance) <= speed) choose();
        } else if (cruising()) {
            cruiseStep();
        } else if (action == Action.PIZZA) {
            if (Delivery.visiting(age) && getParent() instanceof javax.swing.JLayeredPane pane) {
                if (courier == null) courier = new Delivery(pane);
                courier.follow(this, left, age);
            } else dismissCourier();
            if (age >= duration) choose();
        } else if (action == Action.JUMP) {
            velocity += getHeight() * .031;
            place(x, y + velocity);
            if (y >= home.floor()) start(Action.LAND, 8);
        } else if (action != Action.HELD && age >= duration) choose();
        if (reaction != null) reaction.follow(this);
        if (!sleeping() || age % 3 == 0) repaint();
    }

    // Transparent corners and the space above the head should pass clicks to the IDE.
    @Override public boolean contains(int px, int py) {
        if (species == Species.CLAWD && action == Action.IDLE) {
            if (py < getHeight() * 6 / 16) return false;
            if (py >= getHeight() * 11 / 16 && py < getHeight() * 13 / 16) return super.contains(px, py);
        }
        return px >= getWidth() / 7 && px < getWidth() * 6 / 7 && py >= getHeight() / 5 && py < getHeight();
    }
    @Override protected void paintComponent(Graphics g) {
        if (posing()) reaction.pose(g, this, left);
        else species.draw(g, getWidth(), slot, action, age, left);
    }
}
