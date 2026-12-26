package local.let.island;

public final class MediaIdleTest {
    public static void main(String[] args) {
        MediaIdle idle = new MediaIdle();
        int timeout = MediaIdle.DEFAULT_SECONDS;
        idle.update(0, false, false);
        assert idle.remaining(60000, timeout) == -1;
        idle.update(70000, true, true);
        assert idle.remaining(90000, timeout) == -1;
        idle.update(90000, true, false);
        assert idle.remaining(90000, timeout) == 30000;
        // A metadata update, a destroyed controller and a stale paused session
        // must not restart the timeout or resurrect the hidden pill.
        idle.update(100000, true, false);
        idle.update(110000, false, false);
        assert idle.remaining(119999, timeout) == 1;
        assert idle.remaining(120000, timeout) == 0;
        idle.update(130000, true, false);
        assert idle.remaining(130000, timeout) == 0;
        assert idle.remaining(130000, 60) == 20000;
        assert idle.remaining(130000, 0) == -1;
        // Resume while hidden, stop without pausing, resume before expiry.
        idle.update(140000, true, true);
        assert idle.remaining(140000, timeout) == -1;
        idle.update(150000, false, false);
        assert idle.remaining(151000, 15) == 14000;
        idle.update(152000, true, true);
        assert idle.remaining(190000, timeout) == -1;
        // An already paused session on service startup, then a long screen-off interval.
        MediaIdle paused = new MediaIdle();
        paused.update(0, true, false);
        assert paused.remaining(0, timeout) == 30000;
        paused.update(3600000, true, false);
        assert paused.remaining(3600000, timeout) == 0;
    }
}
