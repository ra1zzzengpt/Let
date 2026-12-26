package local.let.island;

public final class CountdownTest {
    public static void main(String[] args) {
        Countdown t = new Countdown();
        assert !t.active() && !t.running();
        t.start(78000, 300000);
        assert Countdown.format(t.remaining(78001)).equals("5:00");
        assert Countdown.format(t.remaining(79000)).equals("4:59");
        t.toggle(228000);
        assert !t.running() && t.active() && t.fraction(888000) == .5f;
        t.toggle(888000);
        assert t.running() && t.remaining(888001) == 149999;
        assert Countdown.format(t.remaining(1037999)).equals("0:01");
        assert t.remaining(1038000) == 0 && t.remaining(9999999) == 0;
        t.stop();
        assert !t.running() && !t.active() && t.fraction(9999999) == 0;
        t.start(5000000, 1500000);
        assert Countdown.format(t.remaining(5000000)).equals("25:00");
    }
}
