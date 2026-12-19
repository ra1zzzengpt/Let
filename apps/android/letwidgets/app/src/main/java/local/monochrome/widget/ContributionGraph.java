package local.monochrome.widget;

import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Typeface;
import java.time.LocalDate;
import java.util.TreeMap;

final class ContributionGraph {
    private static final int[] COLORS = {0xff343434, 0xff505050, 0xff797979, 0xffababab, 0xffe0e0e0};
    private static final String[] MONTHS = {"Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"};
    private static String cachedKey;
    private static Bitmap cachedBitmap;

    static synchronized Bitmap bitmap(String data) {
        LocalDate today = LocalDate.now();
        String key = today + ":" + data;
        if (key.equals(cachedKey)) return cachedBitmap;
        TreeMap<LocalDate, Integer> days = Contributions.decode(data);
        Bitmap bitmap = Bitmap.createBitmap(766, 228, Bitmap.Config.ARGB_8888);
        Canvas canvas = new Canvas(bitmap);

        Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        paint.setTypeface(Typeface.create("sans-serif", Typeface.NORMAL));
        paint.setTextSize(20);
        paint.setColor(0xff999999);
        canvas.drawText("Mo", 0, 78, paint);
        canvas.drawText("We", 0, 134, paint);
        canvas.drawText("Fr", 0, 190, paint);
        LocalDate start = Contributions.start(today);
        int lastMonth = -1;
        int lastLabelWeek = -3;
        for (int week = 0; week < Contributions.WEEKS; week++) {
            LocalDate sunday = start.plusWeeks(week);
            if (sunday.getMonthValue() != lastMonth) {
                if (week < Contributions.WEEKS - 1 && week - lastLabelWeek >= 3) {
                    paint.setColor(0xff999999);
                    canvas.drawText(MONTHS[sunday.getMonthValue()-1], 38 + week * 28, 21, paint);
                    lastLabelWeek = week;
                }
                lastMonth = sunday.getMonthValue();
            }
            for (int row = 0; row < 7; row++) {
                LocalDate day = sunday.plusDays(row);
                if (day.isAfter(today)) continue;
                Integer level = days.get(day);
                // Unknown days are outlines, never shown as confirmed zero activity.
                paint.setStyle(level == null ? Paint.Style.STROKE : Paint.Style.FILL);
                paint.setStrokeWidth(2);
                paint.setColor(level == null ? 0xff5A5A5A : COLORS[level]);
                float x = 38 + week * 28, y = 34 + row * 28;
                canvas.drawRoundRect(x, y, x+21, y+21, 6, 6, paint);
            }
        }
        paint.setStyle(Paint.Style.FILL);
        if (days.isEmpty()) {
            paint.setColor(0xe6242424);
            canvas.drawRect(34, 30, 766, 227, paint);
            paint.setColor(Color.LTGRAY);
            paint.setTextAlign(Paint.Align.CENTER);
            paint.setTextSize(28);
            canvas.drawText("Activity not loaded yet", 400, 136, paint);
        }
        cachedKey = key;
        cachedBitmap = bitmap;
        return bitmap;
    }
    private static String miniKey;
    private static Bitmap miniBitmap;
    static synchronized Bitmap mini(String data, boolean stale) {
        LocalDate today = LocalDate.now();
        String key = today + ":" + stale + ":" + data;
        if (key.equals(miniKey)) return miniBitmap;
        TreeMap<LocalDate, Integer> days = Contributions.decode(data);
        Bitmap bitmap = Bitmap.createBitmap(626, 170, Bitmap.Config.ARGB_8888);
        Canvas canvas = new Canvas(bitmap);

        Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        LocalDate start = Contributions.start(today, 26);
        for (int week=0; week<26; week++) for (int row=0; row<7; row++) {
            LocalDate day = start.plusDays(week*7+row);
            if (day.isAfter(today)) continue;
            Integer level = days.get(day);
            p.setStyle(level == null ? Paint.Style.STROKE : Paint.Style.FILL);
            p.setStrokeWidth(2);
            p.setColor(level == null ? 0xff5A5A5A : COLORS[level]);
            p.setAlpha(stale ? 150 : 255);
            float x = 3+week*24, y = 3+row*24;
            canvas.drawRoundRect(x, y, x+20, y+20, 5, 5, p);
        }
        miniKey = key;
        miniBitmap = bitmap;
        return bitmap;
    }

}
