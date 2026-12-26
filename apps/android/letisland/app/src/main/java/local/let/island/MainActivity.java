package local.let.island;

import android.Manifest;
import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.*;
import android.provider.Settings;
import android.view.*;
import android.widget.*;
import static local.let.island.Card.Kind.*;
import static android.view.ViewGroup.LayoutParams.*;

public final class MainActivity extends Activity {
    private static final int TEXT = 0xfff6f4ff, SUB = 0xffb0adbd, PANEL = 0xff1d1d24,
            ACCENT = 0xffc3b4ff, DARK = 0xff1d1635;
    private SharedPreferences prefs;
    private LinearLayout page;
    private Switch enabled;
    private TextView access, badge;
    private boolean waiting;
    private int pendingMinutes;
    private final SeekBar[] sliders = new SeekBar[3];
    private final String[] keys = {"top", "offset", "width"};
    private final int[] min = {0, -100, 116}, max = {116, 100, 215}, defaults = {38, 0, 136};

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        prefs = getSharedPreferences(IslandService.PREFS, MODE_PRIVATE);
        if (saved != null) {
            waiting = saved.getBoolean("waiting");
            pendingMinutes = saved.getInt("minutes");
        }
        ScrollView scroll = new ScrollView(this);
        scroll.setVerticalScrollBarEnabled(false);
        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            scroll.setOnApplyWindowInsetsListener((v, insets) -> {
                Insets padding = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                v.setPadding(padding.left, padding.top, padding.right, padding.bottom);
                return insets;
            });
        }
        page = column();
        int pad = Math.max(dp(18), (getResources().getDisplayMetrics().widthPixels - dp(520))/2);
        page.setPadding(pad, dp(12), pad, dp(30));
        scroll.addView(page);
        setContentView(scroll);

        LinearLayout heading = row();
        heading.addView(text(R.string.island, 34, TEXT), weighted());
        badge = text(R.string.off, 13, ACCENT);
        badge.setPadding(dp(15), dp(8), dp(15), dp(8));
        heading.addView(badge);
        page.addView(heading);
        section(R.string.preview);
        Showcase showcase = new Showcase(this);
        page.addView(showcase, MATCH_PARENT, dp(192));
        LinearLayout modes = row();
        modes.setPadding(0, dp(10), 0, 0);
        int[] names = {R.string.media, R.string.timer, R.string.charge};
        Card.Kind[] types = {MEDIA, TIMER, CHARGE};
        for (int i = 0; i < names.length; i++) {
            int index = i;
            TextView chip = pill(getString(names[i]));
            modes.addView(chip, choice(i));
            chip.setOnClickListener(v -> {
                select(modes, index);
                showcase.select(types[index]);
            });
        }
        select(modes, 0);
        page.addView(modes);
        section(R.string.appearance);
        LinearLayout style = panel();
        page.addView(style);
        swatches(style, showcase, R.string.surface, Palette.SURFACE, Palette.SURFACES,
                new int[]{R.string.black, R.string.graphite, R.string.grey, R.string.slate, R.string.mocha});
        swatches(style, showcase, R.string.accent, Palette.ACCENT, Palette.ACCENTS,
                new int[]{R.string.white, R.string.silver, R.string.ice, R.string.lilac, R.string.auto_color});
        Switch mono = toggle(style, R.string.mono, R.string.mono_hint);
        mono.setChecked(prefs.getBoolean(Palette.MONO, false));
        mono.setOnCheckedChangeListener((v, checked) -> {
            prefs.edit().putBoolean(Palette.MONO, checked).apply();
            showcase.applyStyle(prefs);
        });
        showcase.applyStyle(prefs);

        LinearLayout options = group();
        enabled = toggle(options, R.string.enable, R.string.enable_hint);
        enabled.setOnClickListener(v -> {
            if (enabled.isChecked()) requestIsland(0);
            else {
                stopService(new Intent(this, IslandService.class));
                status(false);
            }
        });
        access = text(R.string.access_hint, 13, SUB);
        LinearLayout permissions = entry(options, R.string.access, access, text("›", 28, ACCENT));
        permissions.setOnClickListener(v -> {
            if (Alerts.allowed(this)) openAccess();
            else new AlertDialog.Builder(this).setTitle(R.string.access).setMessage(R.string.access_info)
                    .setNegativeButton(android.R.string.cancel, null)
                    .setPositiveButton(R.string.allow, (dialog, which) -> openAccess()).show();
        });
        preference(toggle(options, R.string.hide, R.string.hide_hint), "hide");
        section(R.string.pause_timeout);
        LinearLayout delays = row();
        int[] seconds = {15, 30, 60, 0};
        int[] labels = {R.string.delay_short, R.string.delay_normal, R.string.delay_long, R.string.never};
        int savedDelay = prefs.getInt(MediaIdle.KEY, MediaIdle.DEFAULT_SECONDS);
        int selectedDelay = 1;
        for (int j = 0; j < seconds.length; j++) {
            if (savedDelay == seconds[j]) selectedDelay = j;
            int index = j;
            TextView delay = pill(getString(labels[index]));
            delay.setOnClickListener(v -> {
                select(delays, index);
                prefs.edit().putInt(MediaIdle.KEY, seconds[index]).apply();
            });
            delays.addView(delay, choice(index));
        }
        select(delays, selectedDelay);
        page.addView(delays);
        note(R.string.gestures);
        section(R.string.timer);
        LinearLayout times = row();
        int i = 0;
        for (int minutes : new int[]{5, 15, 25}) {
            TextView button = pill(getString(R.string.minutes, minutes));
            button.setOnClickListener(v -> requestIsland(minutes));
            times.addView(button, choice(i++));
        }
        page.addView(times);
        note(R.string.timer_hint);
        section(R.string.placement);
        LinearLayout positions = panel();
        Switch camera = toggle(positions, R.string.camera, R.string.camera_hint);
        camera.setChecked(IslandService.cameraMode(prefs));
        Switch grip = toggle(positions, R.string.grip, R.string.grip_hint);
        grip.setChecked(prefs.getBoolean("grip", true));
        grip.setOnCheckedChangeListener((v, checked) -> {
            prefs.edit().putBoolean("grip", checked).apply();
            status(enabled.isChecked());
        });
        View gripRow = (View) grip.getParent();
        gripRow.setVisibility(camera.isChecked() ? View.VISIBLE : View.GONE);
        LinearLayout adjustments = column();
        positions.addView(adjustments);
        placementSliders(adjustments, camera.isChecked());
        camera.setOnCheckedChangeListener((v, checked) -> {
            prefs.edit().putBoolean("camera", checked).apply();
            gripRow.setVisibility(checked ? View.VISIBLE : View.GONE);
            placementSliders(adjustments, checked);
            status(enabled.isChecked());
        });
        TextView reset = pill(getString(R.string.reset));
        reset.setOnClickListener(v -> {
            for (int j = 0; j < keys.length; j++) sliders[j].setProgress(defaults[j] - min[j]);
        });
        positions.addView(reset);
        page.addView(positions);
        note(R.string.placement_hint);
    }

    @Override public void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        out.putBoolean("waiting", waiting);
        out.putInt("minutes", pendingMinutes);
    }

    @Override protected void onResume() {
        super.onResume();
        boolean allowed = Alerts.allowed(this);
        access.setText(allowed ? R.string.granted : R.string.access_hint);
        access.setTextColor(allowed ? ACCENT : SUB);
        if (IslandService.active != null) IslandService.active.mediaAccess(allowed);
        if (waiting && Settings.canDrawOverlays(this)) startIsland(pendingMinutes);
        else status(IslandService.active != null && Settings.canDrawOverlays(this));
        waiting = false;
    }

    private void openAccess() {
        try { startActivity(new Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)); }
        catch (ActivityNotFoundException missing) { startActivity(new Intent(Settings.ACTION_SETTINGS)); }
    }

    private void requestIsland(int minutes) {
        if (Settings.canDrawOverlays(this)) { startIsland(minutes); return; }
        status(false);
        pendingMinutes = minutes;
        waiting = true;
        Toast.makeText(this, R.string.permission, Toast.LENGTH_LONG).show();
        try { startActivity(new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:"+getPackageName()))); }
        catch (ActivityNotFoundException missing) {
            waiting = false;
            Toast.makeText(this, R.string.failed, Toast.LENGTH_LONG).show();
        }
    }

    private void startIsland(int minutes) {
        Intent intent = new Intent(this, IslandService.class).putExtra(IslandService.MINUTES, minutes);
        try {
            startForegroundService(intent);
            status(true);
        } catch (IllegalStateException | SecurityException denied) {
            status(false);
            Toast.makeText(this, R.string.failed, Toast.LENGTH_LONG).show();
            return;
        }
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
                && !prefs.getBoolean("asked", false)) {
            prefs.edit().putBoolean("asked", true).apply();
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 1);
        }
    }

    private void status(boolean on) {
        // Leave the compact overlay a clear strip above the heading, also on narrow phones.
        int top = 12;
        if (on) top = IslandService.cameraMode(prefs)
                ? Math.max(0, prefs.getInt("cameraY", 0)) + (prefs.getBoolean("grip", true) ? 24 : 12)
                : prefs.getInt("top", 38) + 20;
        page.setPadding(page.getPaddingLeft(), dp(top), page.getPaddingRight(), dp(30));
        enabled.setChecked(on);
        badge.setText(on ? R.string.on : R.string.off);
        badge.setTextColor(on ? 0xff83e7a9 : SUB);
        badge.setBackground(round(on ? 0xff19342b : PANEL, 20));
    }

    private void preference(Switch item, String key) {
        item.setChecked(prefs.getBoolean(key, false));
        item.setOnCheckedChangeListener((v, checked) -> prefs.edit().putBoolean(key, checked).apply());
    }

    private Switch toggle(LinearLayout parent, int title, int detail) {
        Switch control = new Switch(this);
        control.setContentDescription(getString(title));
        LinearLayout line = entry(parent, title, text(detail, 13, SUB), control);
        line.setOnClickListener(v -> { if (control.isEnabled()) control.performClick(); });
        return control;
    }

    private LinearLayout entry(LinearLayout parent, int title, TextView detail, View end) {
        if (parent.getChildCount() > 0) {
            View divider = new View(this);
            divider.setBackgroundColor(0xff303038);
            parent.addView(divider, MATCH_PARENT, dp(1));
        }
        LinearLayout line = row();
        line.setPadding(0, dp(13), 0, dp(13));
        LinearLayout words = column();
        words.addView(text(title, 16, TEXT));
        words.addView(detail);
        line.addView(words, weighted());
        line.addView(end);
        parent.addView(line);
        return line;
    }

    private void swatches(LinearLayout panel, Showcase showcase, int label, String key, int[] colors, int[] names) {
        LinearLayout heading = row();
        heading.setPadding(0, dp(12), 0, dp(8));
        heading.addView(text(label, 15, TEXT), weighted());
        TextView value = text("", 14, SUB);
        heading.addView(value);
        panel.addView(heading);
        LinearLayout choices = row();
        choices.setPadding(0, 0, 0, dp(12));
        panel.addView(choices);
        int current = Palette.selected(colors, prefs.getInt(key, colors[0]));
        for (int i = 0; i < colors.length; i++) {
            int color = colors[i], name = names[i];
            TextView chip = pill("");
            chip.setContentDescription(getString(label) + ": " + getString(name));
            chip.setTextSize(19);
            chip.setTextColor(Palette.SURFACE.equals(key) ? Color.WHITE : DARK);
            GradientDrawable fill = round(color, 18);
            if (color == Palette.AUTO) {
                fill.setOrientation(GradientDrawable.Orientation.TL_BR);
                fill.setColors(new int[]{0xffc3b4ff, 0xff71ef98, 0xffffb365});
            }
            fill.setStroke(dp(1), 0x30ffffff);
            chip.setBackground(fill);
            chip.setFocusable(true);
            chip.setSelected(color == current);
            if (chip.isSelected()) {
                chip.setText("✓");
                value.setText(name);
            }
            chip.setOnClickListener(v -> {
                if (v.isSelected()) return;
                prefs.edit().putInt(key, color).apply();
                value.setText(name);
                for (int j = 0; j < choices.getChildCount(); j++) {
                    TextView item = (TextView) choices.getChildAt(j);
                    item.setSelected(item == v);
                    item.setText(item == v ? "✓" : "");
                }
                showcase.applyStyle(prefs);
            });
            choices.addView(chip, choice(i));
        }
    }

    private void placementSliders(LinearLayout container, boolean camera) {
        container.removeAllViews();
        // Separate fine tuning from the old absolute placement, also on 1.0 upgrades.
        keys[0] = camera ? "cameraY" : "top";
        keys[1] = camera ? "cameraX" : "offset";
        min[0] = camera ? -12 : 0;
        max[0] = camera ? 20 : 116;
        min[1] = camera ? -12 : -100;
        max[1] = camera ? 12 : 100;
        defaults[0] = camera ? 0 : 38;
        slider(container, 0, camera ? R.string.fine_vertical : R.string.vertical);
        slider(container, 1, R.string.horizontal);
        slider(container, 2, R.string.width);
    }

    private void slider(LinearLayout container, int index, int label) {
        LinearLayout line = row();
        line.setPadding(0, dp(8), 0, 0);
        line.addView(text(label, 15, TEXT), weighted());
        String key = keys[index];
        int initial = prefs.getInt(key, defaults[index]);
        TextView value = text(initial + " dp", 14, ACCENT);
        line.addView(value);
        container.addView(line);
        SeekBar slider = sliders[index] = new SeekBar(this);
        slider.setContentDescription(getString(label));
        slider.setMax(max[index] - min[index]);
        slider.setProgress(initial - min[index]);
        slider.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            public void onProgressChanged(SeekBar bar, int p, boolean user) {
                int position = p + min[index];
                value.setText(position + " dp");
                prefs.edit().putInt(key, position).apply();
                if (index == 0 && enabled.isChecked()) status(true);
            }
            public void onStartTrackingTouch(SeekBar bar) { }
            public void onStopTrackingTouch(SeekBar bar) { }
        });
        container.addView(slider, MATCH_PARENT, dp(48));
    }

    private void select(LinearLayout modes, int index) {
        for (int j = 0; j < modes.getChildCount(); j++) {
            TextView chip = (TextView) modes.getChildAt(j);
            chip.setSelected(j == index);
            chip.setBackground(round(j == index ? ACCENT : PANEL, 32));
            chip.setTextColor(j == index ? DARK : TEXT);
        }
    }

    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    private LinearLayout.LayoutParams weighted() { return new LinearLayout.LayoutParams(0, WRAP_CONTENT, 1); }
    private LinearLayout.LayoutParams choice(int index) {
        LinearLayout.LayoutParams lp = weighted();
        if (index != 0) lp.setMarginStart(dp(6));
        return lp;
    }
    private LinearLayout row() {
        LinearLayout box = new LinearLayout(this);
        box.setGravity(Gravity.CENTER_VERTICAL);
        return box;
    }
    private LinearLayout column() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        return box;
    }
    private LinearLayout panel() {
        LinearLayout box = column();
        box.setPadding(dp(18), dp(4), dp(18), dp(8));
        box.setBackground(round(PANEL, 26));
        return box;
    }
    private LinearLayout group() {
        LinearLayout box = panel();
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT);
        lp.topMargin = dp(18);
        page.addView(box, lp);
        return box;
    }
    private GradientDrawable round(int color, int radius) {
        GradientDrawable shape = new GradientDrawable();
        shape.setCornerRadius(dp(radius));
        shape.setColor(color);
        return shape;
    }
    private TextView text(int resource, int size, int color) { return text(getString(resource), size, color); }
    private TextView text(String title, int size, int color) {
        TextView view = new TextView(this);
        view.setText(title);
        view.setTextSize(size);
        view.setTextColor(color);
        if (color != SUB) view.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        return view;
    }
    private TextView pill(String title) {
        TextView button = text(title, 13, TEXT);
        button.setGravity(Gravity.CENTER);
        button.setBackground(round(0xff30303b, 32));
        button.setMinHeight(dp(48));
        return button;
    }
    private void section(int id) {
        TextView label = text(id, 15, ACCENT);
        label.setPadding(dp(3), dp(20), 0, dp(10));
        page.addView(label);
    }
    private void note(int id) {
        TextView label = text(id, 13, SUB);
        label.setPadding(dp(6), dp(10), dp(6), 0);
        label.setLineSpacing(dp(2), 1);
        page.addView(label);
    }
}
