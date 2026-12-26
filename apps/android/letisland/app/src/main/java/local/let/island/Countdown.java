package local.let.island;

/** Uses monotonic time, including deep sleep. The service owns its lifetime. */
final class Countdown {
    private long duration, started, left;
    private boolean running;

    void start(long now, long millis) {
        duration = left = millis;
        started = now;
        running = true;
    }

    void toggle(long now) {
        left = remaining(now);
        started = now;
        running = !running && left > 0;
    }

    void stop() {
        left = duration = 0;
        running = false;
    }

    boolean active() { return duration > 0; }
    boolean running() { return running; }
    long remaining(long now) { return Math.max(0, left - (running ? now - started : 0)); }
    float fraction(long now) { return active() ? (float) remaining(now) / duration : 0; }

    static String format(long ms) {
        long s = (ms + 999) / 1000;
        return (s / 60) + ":" + (s % 60 < 10 ? "0" : "") + (s % 60);
    }
}
