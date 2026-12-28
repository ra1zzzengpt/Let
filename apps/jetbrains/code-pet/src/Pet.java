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
    enum Action { IDLE, LOOK, WALK, RUN, SLIDE, PIZZA, WAVE, COFFEE, CODE, SLEEP, JUMP, HELD, LAND }

    // A planted foot moves back this far in sprite coordinates while the pet advances.
    static int stepTicks(Action action) { return action == Action.RUN ? 5 : 8; }
    static int stepLength(Action action) { return action == Action.RUN ? 28 : 22; }
    static final int CODE_TICKS = 200, SLIDE_TICKS = 70;

    final Species species;
    final int slot;
    private final Habitat home;
    private final Random random;
    private Point grab;
    private double x, y, velocity, slideFrom;
    private Delivery courier;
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
    int target() { return traveling() || action == Action.SLIDE ? destination : getX(); }
    private boolean traveling() { return action == Action.WALK || action == Action.RUN; }

    private void start(Action next, int length) {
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
        slideFrom = Math.min(slideFrom, home.right());
        place(x, action == Action.HELD || action == Action.JUMP ? y : home.floor());
        if (action == Action.PIZZA) {
            left = getX() > home.right() / 2;
            if (courier != null) courier.follow(this, left, age);
        }
    }
    void settle(int px) {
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
    void coffee() {
        place(x, home.floor());
        napping = false;
        start(Action.COFFEE, 138);
    }

    void code() {
        place(x, home.floor());
        napping = false;
        start(Action.CODE, CODE_TICKS);
    }

    void pizza() {
        place(x, home.floor());
        napping = false;
        left = getX() > home.right() / 2;
        start(Action.PIZZA, Delivery.TICKS);
    }
    void dismissCourier() {
        if (courier != null) {
            courier.dismiss();
            courier = null;
        }
    }
    void slide() {
        napping = false;
        place(x, home.floor());
        slideFrom = x;
        left = x > home.right() / 2.0;
        int distance = Math.min(getWidth() * 6, left ? getX() : home.right() - getX());
        destination = getX() + (left ? -distance : distance);
        start(Action.SLIDE, SLIDE_TICKS);
    }
    static double glide(int age) {
        // Accelerate through the dive, coast, then brake before standing up.
        double p = Math.clamp((age - 4) / 58., 0, 1);
        return p * p * (3 - 2 * p);
    }

    // Pick a destination, not a direction: pause on arrival instead of bouncing off walls.
    private void choose() {
        if (traveling() || action == Action.LAND || action == Action.SLEEP || action == Action.CODE
                || action == Action.PIZZA || action == Action.SLIDE) {
            start(Action.IDLE, random.nextInt(38, 118));
            return;
        }
        int roll = random.nextInt(100);
        if (roll < 29 && home.right() > 0) {
            destination = home.destination(this, random);
            left = destination < x;
            start(roll < 9 ? Action.RUN : Action.WALK, 0);
        } else if (roll < 39) slide();
        else if (roll < 49 && action != Action.COFFEE) coffee();
        else if (roll < 59) code();
        else if (roll < 67) pizza();
        else if (roll < 74) start(Action.SLEEP, random.nextInt(170, 375));
        else if (roll < 83) start(Action.LOOK, 74);
        else if (roll < 91) start(Action.WAVE, 50);
        else if (roll < 96) hop();
        else start(Action.IDLE, random.nextInt(55, 145));
    }

    void step() {
        if (grab != null && action != Action.HELD) return;
        age++;
        if (traveling()) {
            double speed = getWidth() * stepLength(action) / (128.0 * stepTicks(action));
            double distance = destination - x;
            place(x + Math.clamp(distance, -speed, speed), home.floor());
            if (Math.abs(distance) <= speed) choose();
        } else if (action == Action.SLIDE) {
            place(slideFrom + (destination - slideFrom) * glide(age), home.floor());
            if (age >= duration) choose();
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
        if (!sleeping() || age % 3 == 0) repaint();
    }

    // Transparent corners and the space above the head should pass clicks to the IDE.
    @Override public boolean contains(int px, int py) {
        return px >= getWidth() / 7 && px < getWidth() * 6 / 7 && py >= getHeight() / 5 && py < getHeight();
    }
    @Override protected void paintComponent(Graphics g) {
        species.draw(g, getWidth(), slot, action, age, left);
    }
}
