package local.monochrome.widget;

import android.app.Activity;
import android.appwidget.AppWidgetManager;
import android.content.Intent;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.widget.*;

public class ClockSettingsActivity extends Activity {
    private int id;
    private String shape;
    private ClockStyle style;
    private boolean digital;
    private CheckBox panel;
    private View preview;
    private ShapePicker shapes;
    private final LinearLayout[] cards = new LinearLayout[ClockStyle.values().length];

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        setResult(RESULT_CANCELED);
        id = getIntent().getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, -1);
        if (!PixelClockWidget.owns(this, id)) { finish(); return; }
        digital = PixelClockWidget.digital(this, id);
        shape = state == null ? PixelClockWidget.shape(this, id) : state.getString("shape");
        style = state == null ? PixelClockWidget.style(this, id) : ClockStyle.restore(state.getString("style"));

        LinearLayout outer = PhotoUi.root(this);
        ScrollView scroll = new ScrollView(this);
        outer.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        scroll.addView(root);
        PhotoUi.text(this, root, digital ? "Stretch clock" : "Analog clock", 26);
        if (digital) {
            PhotoUi.text(this, root, "Let Display: light, open numerals and round colon dots. Resize for narrow, tall digits; the strokes keep their fine proportions. No date. Tap to open alarms.", 15);
            preview = getLayoutInflater().inflate(R.layout.ios_clock, root, false);
            root.addView(preview, new LinearLayout.LayoutParams(-1, PhotoUi.dp(this, 260)));
            panel = new CheckBox(this);
            panel.setText("Show shaped background");
            panel.setChecked(state == null ? PixelClockWidget.prefs(this).getBoolean(id+"panel",false) : state.getBoolean("panel"));
            root.addView(panel);
            panel.setOnCheckedChangeListener((b,on) -> renderDigital());
            preview.addOnLayoutChangeListener((v,l,t,r,b,ol,ot,or,ob) -> {
                if (r-l != or-ol || b-t != ob-ot) renderDigital();
            });
        } else {
            PhotoUi.text(this, root, "Pick a face. Material You follows your wallpaper and theme on Android 12 and later.", 15);
            gallery(root);
        }
        PhotoUi.text(this, root, digital ? "Shape" : "Customize shape", 18);
        shapes = new ShapePicker(this, WidgetAppearance.SHAPES, shape, value -> {
            shape = value;
            if (digital) { panel.setChecked(true); renderDigital(); }
            else updateCard(style);
        });
        root.addView(shapes);
        PhotoUi.text(this, root, "You can reopen these settings from LetWidgets → Widget shapes, or the launcher's widget edit control.", 14);
        PhotoUi.button(this, outer, "Save", v -> {
            android.content.SharedPreferences.Editor edit = PixelClockWidget.prefs(this).edit().putString(id+"shape",shape);
            if (digital) edit.putBoolean(id+"panel",panel.isChecked());
            else edit.putString(id+"style",style.name());
            edit.apply();
            PixelClockWidget.render(this, id);
            setResult(RESULT_OK, new Intent().putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, id));
            finish();
        });
    }

    private void gallery(LinearLayout root) {
        LinearLayout row = null;
        for (ClockStyle face : ClockStyle.values()) {
            if (face.ordinal() % 2 == 0) {
                row = new LinearLayout(this);
                root.addView(row, new LinearLayout.LayoutParams(-1,-2));
            }
            LinearLayout card = new LinearLayout(this);
            cards[face.ordinal()] = card;
            card.setOrientation(LinearLayout.VERTICAL);
            card.setGravity(Gravity.CENTER);
            card.setFocusable(true);
            card.setContentDescription(face.name());
            int gap = PhotoUi.dp(this, 4);
            LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, -2, 1);
            params.setMargins(gap, gap, gap, gap);
            row.addView(card, params);
            PhotoUi.text(this, card, face.name(), 15).setGravity(Gravity.CENTER);
            card.setOnClickListener(v -> {
                ClockStyle old = style;
                style = face;
                shape = face.shape;
                shapes.select(shape);
                if (old != style) updateCard(old);
                updateCard(style);
            });
            updateCard(face);
        }
    }

    private void updateCard(ClockStyle face) {
        LinearLayout card = cards[face.ordinal()];
        boolean selected = face == style;
        card.setSelected(selected);
        card.setBackgroundResource(selected ? R.drawable.mode_active : R.drawable.mode_idle);
        if (card.getChildCount() > 1) card.removeViewAt(0);
        View clock = ClockFace.analog(this, face, selected ? shape : face.shape).apply(this, card);
        clock.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, PhotoUi.dp(this, 128));
        int margin = PhotoUi.dp(this, 10);
        lp.setMargins(margin, margin, margin, 0);
        card.addView(clock, 0, lp);
    }

    private void renderDigital() {
        int w = preview.getWidth(), h = preview.getHeight();
        if (w == 0 || h == 0) return;
        ImageView face = preview.findViewById(R.id.clock_surface);
        face.setImageBitmap(panel.isChecked() ? WidgetAppearance.surface(shape,w,h) : null);
        int[] p = panel.isChecked() ? WidgetAppearance.padding(shape,"clock",w,h,getResources().getDisplayMetrics().density) : new int[]{8,8};
        TextClock digits = preview.findViewById(R.id.clock_digits);
        digits.setPadding(p[0],p[1],p[0],p[1]);
        ClockFace.sizeDigital(digits,w-2*p[0],h-2*p[1]);
    }

    @Override protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        out.putString("shape",shape);
        out.putString("style",style.name());
        if (panel != null) out.putBoolean("panel",panel.isChecked());
    }
}
