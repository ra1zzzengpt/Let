package local.let.island;

import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.*;
import android.view.Gravity;
import android.widget.FrameLayout;
import static local.let.island.Card.Kind.*;

/** A silent local demo. Never connects to the device's media sessions. */
final class Showcase extends FrameLayout implements IslandView.Host {
    private final IslandView sample;
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path path = new Path();
    private final float density = getResources().getDisplayMetrics().density;
    private Card.Kind mode = MEDIA;
    private boolean running = true;
    private int track;
    private int seconds = 272;
    private final Runnable beat = this::step;

    Showcase(Context context) {
        super(context);
        setWillNotDraw(false);
        sample = new IslandView(context, this);
        addView(sample, new LayoutParams(1, 1, Gravity.CENTER));
    }

    void applyStyle(SharedPreferences prefs) { sample.applyStyle(prefs); }

    void select(Card.Kind kind) {
        mode = kind;
        running = true;
        seconds = kind == TIMER ? 897 : 83;
        update();
        sample.expand(kind != CHARGE);
    }

    @Override protected void onSizeChanged(int w, int h, int oldW, int oldH) {
        sample.configure(w - sample.dp(30), 138, null);
        if (oldW == 0) select(MEDIA);
    }

    @Override protected void onWindowVisibilityChanged(int visibility) {
        super.onWindowVisibilityChanged(visibility);
        removeCallbacks(beat);
        if (visibility == VISIBLE) postDelayed(beat, 1000);
    }

    @Override protected void onDetachedFromWindow() {
        removeCallbacks(beat);
        super.onDetachedFromWindow();
    }

    private void step() {
        if (running && (mode == MEDIA || mode == TIMER)) {
            if (mode == TIMER) seconds = seconds <= 1 ? 900 : seconds-1;
            else seconds = (seconds+1)%238;
            update();
        }
        postDelayed(beat, 1000);
    }

    private String string(int id) { return getContext().getString(id); }
    private void update() {
        switch (mode) {
            case TIMER:
                sample.show(new Card(TIMER, string(R.string.timer), Countdown.format(seconds*1000L), null, running, seconds/900f));
                break;
            case CHARGE:
                sample.show(new Card(CHARGE, string(R.string.charging), "82%", null, false, .82f));
                break;
            default:
                String[] titles = {string(R.string.demo_title), "Afterglow", "Ultraviolet"};
                sample.show(new Card(MEDIA, titles[track], string(R.string.demo_artist), null, running, seconds/238f));
        }
    }

    @Override public void resize(int width, int height) {
        LayoutParams lp = (LayoutParams)sample.getLayoutParams();
        lp.width = width;
        lp.height = height;
        sample.setLayoutParams(lp);
    }

    @Override public void action(Card.Action action) {
        switch (action) {
            case TOGGLE: running = !running; break;
            case STOP: seconds = 900; running = false; sample.expand(false); break;
            case NEXT: track = (track+1)%3; seconds = 0; break;
            case PREVIOUS: track = (track+2)%3; seconds = 0; break;
        }
        update();
    }

    @Override public void dismiss() { sample.expand(false); }
    @Override public void expanded(boolean open) { }

    @Override protected void onDraw(Canvas c) {
        float w = getWidth(), h = getHeight();
        path.reset();
        path.addRoundRect(0, 0, w, h, 29*density, 29*density, Path.Direction.CW);
        c.clipPath(path);
        paint.setStyle(Paint.Style.FILL);
        paint.setShader(new LinearGradient(0,h,w,0, new int[]{0xff393269,0xff8577d5,0xffcfbdfc,0xfffaaf9d}, null, Shader.TileMode.CLAMP));
        c.drawRect(0,0,w,h,paint);
        paint.setShader(null);
        paint.setStyle(Paint.Style.STROKE);
        paint.setStrokeWidth(.75f*density);
        for (int i = 0; i < 46; i++) {
            float f = i/45f;
            paint.setColor(Color.argb((int)(40 + 80*f), 255, 233, 255));
            path.reset();
            path.moveTo(-.1f*w, (.05f + .75f*f)*h);
            path.cubicTo(.36f*w, (-.45f+.9f*f)*h, .54f*w, (1.32f+f)*h, 1.12f*w, (.1f+.48f*f)*h);
            c.drawPath(path, paint);
        }
    }
}
