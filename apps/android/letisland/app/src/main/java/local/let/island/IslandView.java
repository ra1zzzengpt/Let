package local.let.island;

import android.animation.ValueAnimator;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.os.SystemClock;
import android.text.TextPaint;
import android.text.TextUtils;
import android.view.*;
import android.view.animation.PathInterpolator;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import static local.let.island.Card.Action.*;
import static local.let.island.Card.Kind.*;

/** The preview and the overlay use the same artwork, gestures and morph. */
final class IslandView extends FrameLayout {
    interface Host {
        void resize(int width, int height);
        void action(Card.Action action);
        void expanded(boolean open);
        void dismiss();
    }

    private final Host host;
    private float density;
    private final TextPaint ink = new TextPaint(Paint.ANTI_ALIAS_FLAG);
    private final Path path = new Path();
    private final RectF rect = new RectF();
    private final LinearLayout buttons;
    private final Control previous, toggle, next, stop;
    private final GradientDrawable shell = new GradientDrawable();
    private final GradientDrawable cover = new GradientDrawable(GradientDrawable.Orientation.TL_BR,
            new int[]{0xffffb88c, 0xffe872be, 0xff663dc8, 0xff17133c});
    private int surface, accentChoice;
    private Paint grayscale;
    private Card card;
    private boolean open;
    private int limit, compactWidth, compactHeight, header, width, height;
    private float expansion, downY;
    private ValueAnimator morph;

    IslandView(Context context, Host host) {
        super(context);
        this.host = host;
        density = getResources().getDisplayMetrics().density;
        setBackground(shell);
        setClipToOutline(true);
        buttons = new LinearLayout(context);
        buttons.setGravity(Gravity.CENTER);
        previous = new Control(PREVIOUS, R.string.previous);
        toggle = new Control(TOGGLE, R.string.pause);
        next = new Control(NEXT, R.string.next);
        stop = new Control(STOP, R.string.stop);
        LayoutParams p = new LayoutParams(-1, dp(50), Gravity.BOTTOM);
        p.bottomMargin = dp(6);
        addView(buttons, p);
        setOnClickListener(v -> {
            if (card.kind == CHARGE) host.dismiss();
            else expand(!open);
        });
    }

    int dp(float value) { return Math.round(value * density); }

    void applyStyle(SharedPreferences prefs) {
        surface = Palette.selected(Palette.SURFACES, prefs.getInt(Palette.SURFACE, Palette.SURFACES[0]));
        accentChoice = Palette.selected(Palette.ACCENTS, prefs.getInt(Palette.ACCENT, Palette.ACCENTS[0]));
        shell.setColor(surface);
        if (prefs.getBoolean(Palette.MONO, false)) {
            if (grayscale == null) {
                ColorMatrix matrix = new ColorMatrix();
                matrix.setSaturation(0);
                grayscale = new Paint();
                grayscale.setColorFilter(new ColorMatrixColorFilter(matrix));
            }
        } else grayscale = null;
        for (int i = 0; i < buttons.getChildCount(); i++) buttons.getChildAt(i).invalidate();
        invalidate();
    }

    void configure(int availablePx, int compactDp, CameraPlacement camera) {
        density = getResources().getDisplayMetrics().density;
        compactHeight = camera == null ? dp(38) : camera.height;
        header = camera == null ? 0 : camera.header;
        limit = Math.min(dp(364), availablePx);
        compactWidth = dp(compactDp);
        if (card != null) resize(false);
    }

    void show(Card state) {
        boolean change = card == null || state.kind != card.kind;
        if (change || state.playing != card.playing) {
            boolean media = state.kind == MEDIA;
            previous.setVisibility(media ? VISIBLE : GONE);
            next.setVisibility(media ? VISIBLE : GONE);
            stop.setVisibility(state.kind == TIMER ? VISIBLE : GONE);
            toggle.setContentDescription(getContext().getString(state.playing ? R.string.pause : R.string.resume));
            toggle.invalidate();
        }
        if (change || !state.title.equals(card.title) || !state.detail.equals(card.detail))
            setContentDescription(state.title + ", " + state.detail);
        card = state;
        if (change) resize(width > 0 && isAttachedToWindow());
        invalidate();
    }

    void finishMorph() { resize(false); }

    boolean expanded() { return open; }

    void expand(boolean value) {
        if (open == value) return;
        open = value;
        resize(true);
        host.expanded(open);
    }

    private void resize(boolean animate) {
        if (morph != null) morph.cancel();
        int collapsed = card.kind == IDLE ? compactWidth - dp(30) : compactWidth;
        if (card.kind == TIMER) collapsed = Math.max(collapsed, dp(158));
        if (card.kind == CHARGE) collapsed = dp(124);
        int w = open ? limit : Math.min(limit, collapsed);
        int h = open ? dp(card.controls() ? 148 : 84) + header : compactHeight;
        float end = open ? 1 : 0;
        if (!animate || !ValueAnimator.areAnimatorsEnabled() || (w == width && h == height && expansion == end)) {
            frame(w, h, end);
            return;
        }
        int w0 = width, h0 = height;
        float start = expansion;
        morph = ValueAnimator.ofFloat(0, 1);
        morph.setDuration(open ? 390 : 310);
        morph.setInterpolator(new PathInterpolator(.2f, .9f, .26f, 1.045f));
        morph.addUpdateListener(a -> {
            float f = (float) a.getAnimatedValue();
            frame(w0 + Math.round((w-w0)*f), h0 + Math.round((h-h0)*f), start + (end-start)*f);
        });
        morph.start();
    }

    private void frame(int w, int h, float fraction) {
        width = w;
        height = h;
        expansion = Math.max(0, Math.min(1, fraction));
        shell.setCornerRadius(compactHeight*.5f*(1-expansion) + dp(33)*expansion);
        buttons.setAlpha(Math.max(0, expansion*2 - 1));
        buttons.setVisibility(card.controls() && expansion > .5f ? VISIBLE : GONE);
        host.resize(w, h);
        invalidate();
    }

    @Override protected void onDetachedFromWindow() {
        if (morph != null) morph.cancel();
        open = false; // Reattach in compact mode even if a pause timeout interrupted the controls.
        super.onDetachedFromWindow();
    }

    @Override public boolean onInterceptTouchEvent(MotionEvent e) {
        if (e.getActionMasked() == MotionEvent.ACTION_DOWN) downY = e.getRawY();
        return e.getActionMasked() == MotionEvent.ACTION_MOVE && downY - e.getRawY() > dp(18);
    }

    @Override public boolean onTouchEvent(MotionEvent e) {
        if (e.getActionMasked() == MotionEvent.ACTION_UP && downY - e.getRawY() > dp(18)) {
            cancelLongPress();
            setPressed(false);
            if (open) expand(false); else host.dismiss();
            return true;
        }
        return super.onTouchEvent(e);
    }

    @Override protected void onDraw(Canvas c) {
        super.onDraw(c);
        if (card == null) return;
        c.save();
        c.scale(density, density);
        float w = getWidth()/density;
        float half = compactHeight / (2*density);
        float inset = header / density * expansion;
        c.translate(0, inset);
        float x = 22 + 18*expansion, y = half + (40-half)*expansion;
        float icon = Math.min(24, half*2 - 6);
        int accent = Palette.accent(accentChoice, card.accent());
        if (card.kind != IDLE || expansion > .4f) thumbnail(c, x, y, icon + (48-icon)*expansion, accent);
        if (card.kind == MEDIA) {
            float time = SystemClock.uptimeMillis() / 190f;
            for (int i = 0; i < 6; i++) {
                float h = card.playing ? 4 + 15*Math.abs((float)Math.sin(time + i*1.7f)) : 4;
                float cx = w - 34 + i*3.7f - 4*expansion;
                ink.setColor(accent);
                c.drawRoundRect(cx, y-h/2, cx+2.4f, y+h/2, 1.2f, 1.2f, ink);
            }
            if (card.playing && ValueAnimator.areAnimatorsEnabled()) postInvalidateDelayed(50);
        }
        if (expansion < .45f && (card.kind == TIMER || card.kind == CHARGE)) {
            boolean charging = card.kind == CHARGE;
            text(c, card.detail, w-(charging ? 26 : 30), y+5, charging ? 13 : 15, accent,
                    charging ? 40 : 54, 1-expansion/.45f, Paint.Align.CENTER);
        }
        if (expansion > .4f) {
            float alpha = (expansion-.4f)/.6f;
            text(c, card.title, 77, 37, 16, Color.WHITE, w-130, alpha, Paint.Align.LEFT);
            text(c, card.detail, 77, 56, 13, card.kind == MEDIA ? 0xffd0d0d0 : accent, w-110, alpha, Paint.Align.LEFT);
            if (card.controls()) {
                ink.setColor(0x42ffffff);
                c.drawRoundRect(23, 78, w-23, 82, 2, 2, ink);
                ink.setColor(accent);
                c.drawRoundRect(23, 78, 23+(w-46)*card.progress, 82, 2, 2, ink);
            }
        }
        c.restore();
    }

    private void text(Canvas canvas, String s, float x, float y, float size, int color, float max, float alpha, Paint.Align align) {
        ink.setTextSize(size);
        ink.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        ink.setColor(color);
        ink.setAlpha((int)(255 * alpha));
        ink.setTextAlign(align);
        canvas.drawText(TextUtils.ellipsize(s, ink, Math.max(0,max), TextUtils.TruncateAt.END).toString(), x, y, ink);
    }

    private void thumbnail(Canvas c, float x, float y, float size, int color) {
        c.save();
        c.translate(x-size/2, y-size/2);
        c.scale(size/48, size/48);
        rect.set(0, 0, 48, 48);
        path.reset();
        path.addRoundRect(rect, 12, 12, Path.Direction.CW);
        c.clipPath(path);
        // Apply grayscale to artwork only, never to the selected timer/charge accent.
        if (card.kind == MEDIA) {
            if (grayscale != null) c.saveLayer(rect, grayscale);
            artwork(c);
            if (grayscale != null) c.restore();
        } else if (card.kind == TIMER || card.kind == DONE || card.kind == CHARGE) {
            ink.setColor(color);
            ink.setStyle(Paint.Style.STROKE);
            ink.setStrokeWidth(5);
            ink.setStrokeCap(Paint.Cap.ROUND);
            ink.setAlpha(60);
            c.drawCircle(24,24,20,ink);
            ink.setAlpha(255);
            c.drawArc(4,4,44,44,-90,360*card.progress,false,ink);
            ink.setStyle(Paint.Style.FILL);
            if (card.kind == CHARGE) {
                path.reset();
                path.moveTo(28,9); path.lineTo(14,26); path.lineTo(23,26);
                path.lineTo(20,39); path.lineTo(34,21); path.lineTo(25,21); path.close();
                c.drawPath(path,ink);
            } else c.drawRoundRect(18,18,30,30,3,3,ink);
        } else {
            ink.setColor(color);
            c.drawCircle(24,24,23,ink);
            ink.setColor(surface);
            c.drawRoundRect(9,17,39,31,7,7,ink);
        }
        c.restore();
    }

    private void artwork(Canvas c) {
        if (card.image != null) {
            card.image.setBounds(0,0,48,48);
            card.image.draw(c);
        } else {
            cover.setBounds(0,0,48,48);
            cover.draw(c);
            ink.setColor(0xffffe2b5);
            c.drawCircle(30,17,8,ink);
            ink.setColor(0x99462c76);
            c.drawCircle(9,55,33,ink);
            ink.setColor(0xff221b49);
            c.drawCircle(44,58,32,ink);
        }
    }

    private final class Control extends View {
        final Card.Action action;
        Control(Card.Action action, int description) {
            super(IslandView.this.getContext());
            this.action = action;
            setContentDescription(getContext().getString(description));
            setOnClickListener(v -> host.action(action));
            setFocusable(true);
            buttons.addView(this, dp(72), dp(50));
        }

        @Override public CharSequence getAccessibilityClassName() { return "android.widget.Button"; }
        @Override protected void drawableStateChanged() { super.drawableStateChanged(); invalidate(); }
        @Override protected void onDraw(Canvas c) {
            c.save();
            c.translate(getWidth()/2f, getHeight()/2f);
            c.scale(density, density);
            boolean pressed = isPressed() || isFocused();
            ink.setColor(accentChoice == Palette.AUTO ? (pressed ? card.accent() : Color.WHITE) : accentChoice);
            if (pressed && accentChoice != Palette.AUTO) ink.setAlpha(165);
            if (action == TOGGLE && card.playing) {
                c.drawRoundRect(-9,-11,-3,11,2,2,ink);
                c.drawRoundRect(3,-11,9,11,2,2,ink);
            } else if (action == STOP) {
                c.drawRoundRect(-9,-9,9,9,3,3,ink);
            } else {
                if (action == PREVIOUS) c.scale(-1,1);
                if (action != TOGGLE) {
                    c.scale(.8f,.8f);
                    c.drawRoundRect(7,-11,11,11,2,2,ink);
                    c.translate(-2,0);
                }
                path.reset();
                path.moveTo(-7,-12); path.lineTo(11,0); path.lineTo(-7,12); path.close();
                c.drawPath(path, ink);
            }
            c.restore();
        }
    }
}
