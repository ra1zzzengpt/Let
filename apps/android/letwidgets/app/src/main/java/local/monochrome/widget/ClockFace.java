package local.monochrome.widget;

import android.content.Context;
import android.graphics.*;
import android.widget.RemoteViews;
import java.time.LocalDate;
import java.util.Locale;

/** Only the lettering is rasterized. The launcher tints the layers and runs the hands. */
final class ClockFace {
    private static final int SIZE = 384;

    static RemoteViews analog(Context c, ClockStyle style, String shape) {
        int layout;
        switch (style) {
            case Numeral: layout = R.layout.analog_round; break;
            case Clover: layout = R.layout.analog_clover; break;
            case Day: layout = R.layout.analog_outline; break;
            default: layout = R.layout.analog_bloom;
        }
        RemoteViews views = new RemoteViews(c.getPackageName(), layout);
        // Always reset the source: a launcher can reapply to a previously customized layout.
        if (style.shape.equals(shape)) {
            int dial = style == ClockStyle.Scallop ? R.drawable.clock_dial
                    : style == ClockStyle.Clover ? R.drawable.clock_clover : R.drawable.clock_round;
            views.setImageViewResource(R.id.clock_surface, dial);
        } else {
            views.setImageViewBitmap(R.id.clock_surface, WidgetAppearance.surface(shape, SIZE, SIZE));
        }
        if (style == ClockStyle.Clover) return views;

        Locale locale = c.getResources().getConfiguration().getLocales().get(0);
        String label = style.label(LocalDate.now(), locale);
        Bitmap marks = Bitmap.createBitmap(SIZE, SIZE, Bitmap.Config.ARGB_8888);
        Canvas canvas = new Canvas(marks);
        canvas.scale(SIZE / 200f, SIZE / 200f);
        Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        p.setTextLocale(locale);
        p.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        float scale = style.shape.equals(shape) ? 1f : contentScale(shape);
        canvas.scale(scale, scale, 100, 100);
        if (style == ClockStyle.Scallop) {
            p.setTextSize(19);
            p.setTextSize(19 * Math.min(1, 99 / p.measureText(label)));
            Path arc = new Path();
            arc.addArc(26, 26, 174, 174, 180, 180);
            canvas.drawTextOnPath(label, arc, (74 * (float)Math.PI - p.measureText(label)) / 2, 0, p);
        } else if (style == ClockStyle.Day) {
            Bitmap badge = Bitmap.createBitmap(SIZE, SIZE, Bitmap.Config.ARGB_8888);
            Canvas plate = new Canvas(badge);
            plate.scale(SIZE / 200f, SIZE / 200f);
            plate.scale(scale, scale, 100, 100);
            plate.drawRoundRect(149, 87, 189, 113, 9, 9, p);
            views.setImageViewBitmap(R.id.clock_badge, badge);
            p.setTextSize(16);
            p.setTextAlign(Paint.Align.CENTER);
            canvas.drawText(label, 169, 100 - (p.ascent() + p.descent()) / 2, p);
        } else {
            p.setTypeface(Typeface.create("sans-serif-black", Typeface.NORMAL));
            p.setTextSize(80);
            numeral(canvas, p, "12", 100, 48, 78, 59);
            numeral(canvas, p, "3", 164, 100, 43, 55);
            numeral(canvas, p, "6", 100, 157, 44, 64);
            numeral(canvas, p, "9", 35, 100, 44, 60);
        }
        views.setImageViewBitmap(R.id.clock_marks, marks);
        if (!label.isEmpty()) views.setContentDescription(R.id.clock_root, label);
        return views;
    }

    private static float contentScale(String shape) {
        if ("Soft star".equals(shape)) return .66f;
        if ("Clover".equals(shape)) return .72f;
        if ("Bloom".equals(shape)) return .80f;
        if ("Scallop".equals(shape)) return .88f;
        return MaterialShape.decorative(shape) ? .76f : 1f;
    }

    private static void numeral(Canvas c, Paint p, String text, float x, float y, float w, float h) {
        Path glyph = new Path();
        p.getTextPath(text, 0, text.length(), 0, 0, glyph);
        RectF bounds = new RectF();
        glyph.computeBounds(bounds, true);
        Matrix fit = new Matrix();
        fit.setRectToRect(bounds, new RectF(x-w/2, y-h/2, x+w/2, y+h/2), Matrix.ScaleToFit.FILL);
        glyph.transform(fit);
        c.drawPath(glyph, p);
    }

    static void sizeDigital(android.widget.TextClock clock,int width,int height) {
        ClockTypography.Fit fit=ClockTypography.fit(clock.getContext(),width,height);
        clock.setTypeface(fit.typeface);clock.setFontFeatureSettings("tnum");
        clock.setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX,fit.size);clock.setTextScaleX(fit.scale);
    }
}
