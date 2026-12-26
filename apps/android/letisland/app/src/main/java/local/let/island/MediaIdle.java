package local.let.island;

/** Measure one continuous playback gap, including screen-off time, using elapsedRealtime. */
final class MediaIdle {
    static final String KEY = "mediaIdleSeconds";
    static final int DEFAULT_SECONDS = 30;
    private boolean seenMedia;
    private long silentSince = -1;

    void update(long now, boolean hasMedia, boolean playing) {
        // The separate idle-pill preference governs startup before any media is seen.
        if (hasMedia) seenMedia = true;
        if (playing) silentSince = -1;
        else if (seenMedia && silentSince < 0) silentSince = now;
    }

    /** -1: no deadline, 0: hide, positive: schedule a single wake-up. */
    long remaining(long now, int seconds) {
        if (seconds <= 0 || silentSince < 0) return -1;
        return Math.max(0, seconds * 1000L - (now - silentSince));
    }
}
