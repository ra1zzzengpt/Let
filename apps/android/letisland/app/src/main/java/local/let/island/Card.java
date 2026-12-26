package local.let.island;

import android.graphics.drawable.Drawable;

/** A single frame of content. No notification bodies or PendingIntents are retained. */
final class Card {
    enum Kind { IDLE, MEDIA, TIMER, DONE, CHARGE }
    enum Action { PREVIOUS, TOGGLE, NEXT, STOP }
    final Kind kind;
    final String title, detail;
    final Drawable image;
    final boolean playing;
    final float progress;

    Card(Kind kind, String title, String detail, Drawable image, boolean playing, float progress) {
        this.kind = kind;
        this.title = title;
        this.detail = detail;
        this.image = image;
        this.playing = playing;
        this.progress = Math.min(1, Math.max(0, progress));
    }

    boolean controls() { return kind == Kind.MEDIA || kind == Kind.TIMER; }
    int accent() {
        switch (kind) {
            case DONE:
            case TIMER: return 0xffffb365;
            case CHARGE: return 0xff71ef98;
            default: return 0xffc3b4ff;
        }
    }
}
