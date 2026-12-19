package local.monochrome.widget;

import android.app.Activity;
import android.appwidget.AppWidgetManager;
import android.content.ComponentName;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.provider.Settings;
import android.view.View;
import android.view.WindowInsets;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

public class MainActivity extends Activity {
    private final Handler handler = new Handler();
    private View preview, miniPreview, modePreview, photoPreview, streakPreview, analogPreview, clockPreview, weatherPreview;
    private int photoPreviewIndex, photoPreviewGeneration;
    private TextView modeStatus;
    private Button access;
    private final Runnable tick = new Runnable() {
        public void run() { render(); handler.postDelayed(this, 1000); }
    };
    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        AppSettings.read(this);
        ScrollView scroll = new ScrollView(this);
        final LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL); root.setPadding(dp(20), dp(24), dp(20), dp(24));
        root.setBackgroundColor(Color.rgb(18,18,18)); scroll.addView(root); setContentView(scroll);
        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            root.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
                public WindowInsets onApplyWindowInsets(View v, WindowInsets insets) {
                    android.graphics.Insets bars = insets.getInsets(WindowInsets.Type.systemBars());
                    root.setPadding(dp(20)+bars.left, dp(24)+bars.top, dp(20)+bars.right, dp(24)+bars.bottom);
                    return insets;
                }
            });
        }
        text(root, "LetWidgets", 28, "#E0E0E0");
        text(root, "Your moments. Your activity. Your focus.", 15, "#A0A0A0");
        button(root, "GitHub and server settings", v -> startActivity(new Intent(this, SettingsActivity.class)));
        button(root, "Widget shapes", v -> startActivity(new Intent(this, AppearanceActivity.class)));
        text(root, "Pixel-style clocks & weather", 22, "#E0E0E0");
        analogPreview=getLayoutInflater().inflate(R.layout.analog_bloom,root,false);
        root.addView(analogPreview,new LinearLayout.LayoutParams(dp(190),dp(190)));
        button(root, "Add analog clock", v -> pin(PixelClockWidget.class));
        text(root, "Pixel-style Minimal, Numeral and Outline faces, with ten Material shapes in gray. Tap any clock to open alarms; customize it under Widget shapes.",14,"#A0A0A0");
        clockPreview=getLayoutInflater().inflate(R.layout.ios_clock,root,false);
        root.addView(clockPreview,new LinearLayout.LayoutParams(-1,dp(230)));
        clockPreview.addOnLayoutChangeListener((v,l,t,r,b,ol,ot,or,ob)->{if(r>l&&b>t)ClockFace.sizeDigital(v.findViewById(R.id.clock_digits),r-l-8,b-t-8);});
        clockPreview.setOnClickListener(v->startActivity(new Intent(this,AlarmActivity.class)));
        analogPreview.setOnClickListener(v->startActivity(new Intent(this,AlarmActivity.class)));
        ((ImageView)analogPreview.findViewById(R.id.clock_surface)).setImageBitmap(ClockFace.dial("Circle","Minimal",400));
        button(root, "Add stretch clock", v -> pin(IosClockWidget.class));
        text(root, "Let Display: light, open numerals with fine strokes and round punctuation. Drag the handles to change height and width. No date. Transparent or shaped background.",14,"#A0A0A0");
        weatherPreview=getLayoutInflater().inflate(R.layout.weather_widget,root,false);
        root.addView(weatherPreview,new LinearLayout.LayoutParams(dp(180),dp(180)));
        ((ImageView)weatherPreview.findViewById(R.id.weather_surface)).setImageBitmap(WidgetAppearance.surface("Rounded",360,360));
        ((TextView)weatherPreview.findViewById(R.id.weather_city)).setText("Saint Petersburg");
        ((TextView)weatherPreview.findViewById(R.id.weather_temp)).setText("-12°");
        ((TextView)weatherPreview.findViewById(R.id.weather_detail)).setText("Partly cloudy\n↑ -8°   ↓ -15°");
        ((TextView)weatherPreview.findViewById(R.id.weather_status)).setText("09:41");
        ((ImageView)weatherPreview.findViewById(R.id.weather_icon)).setImageBitmap(WeatherArt.icon(this,2,true));
        try {
            org.json.JSONArray hours=new org.json.JSONArray();int[] temps={-12,-11,-10,-9,-10,-12};
            for(int i=0;i<temps.length;i++){org.json.JSONObject item=new org.json.JSONObject();item.put("h",10+i);item.put("temp",temps[i]);item.put("code",i<2?2:3);item.put("day",true);hours.put(item);}
            ImageView strip=weatherPreview.findViewById(R.id.weather_strip);strip.setImageBitmap(WeatherArt.strip(this,hours,dp(160),dp(38)));strip.setVisibility(View.VISIBLE);
        } catch(Exception ignored) {}
        text(root,"Weather · 2 × 2 card preview · sample data",13,"#A0A0A0");
        button(root, "Add Material weather", v -> pin(WeatherWidget.class));
        text(root, "After adding, tap Choose a city. Select one or two cities per widget. Fits a narrow 1 × 2 column, a horizontal 2 × 1 strip or a larger card. Invisible left/right quarters switch cities, just like Photos. Tap the middle to open weather.",14,"#A0A0A0");
        text(root, "Photos · 2 × 2 and larger", 18, "#E0E0E0");
        text(root, "Your photos in soft clock-inspired shapes. Monochrome, automatic rotation and an archive of your originals.", 14, "#A0A0A0");
        photoPreview = getLayoutInflater().inflate(R.layout.photo_widget, root, false);
        root.addView(photoPreview, new LinearLayout.LayoutParams(-1, dp(230)));
        photoPreview.findViewById(R.id.photo_empty).setOnClickListener(v -> startActivity(new Intent(this, PhotoSettingsActivity.class)));
        photoPreview.findViewById(R.id.photo_previous).setOnClickListener(v -> { photoPreviewIndex--; renderPhotoPreview(); });
        photoPreview.findViewById(R.id.photo_next).setOnClickListener(v -> { photoPreviewIndex++; renderPhotoPreview(); });
        button(root, "Choose photos & customize", v -> startActivity(new Intent(this, PhotoSettingsActivity.class)));
        button(root, "Add Photos", v -> pin(PhotoWidget.class));
        text(root, "GitHub + Server · 4 × 2", 18, "#E0E0E0");
        preview = getLayoutInflater().inflate(R.layout.widget, root, false);
        root.addView(preview, new LinearLayout.LayoutParams(-1, dp(156)));
        preview.findViewById(R.id.refresh).setOnClickListener(v -> refresh());
        View.OnClickListener profile = v -> {
            String name = AppSettings.read(this).user.username;
            startActivity(name.isEmpty() ? new Intent(this, SettingsActivity.class) : new Intent(Intent.ACTION_VIEW, android.net.Uri.parse("https://github.com/" + name)));
        };
        preview.findViewById(R.id.github_link).setOnClickListener(profile);
        preview.findViewById(R.id.contributions).setOnClickListener(profile);
        button(root, "Add GitHub + Server", v -> pin(StatusWidget.class));

        text(root, "Contributions · 2 × 1", 18, "#E0E0E0");
        miniPreview = getLayoutInflater().inflate(R.layout.calendar_widget, root, false);
        root.addView(miniPreview, new LinearLayout.LayoutParams(dp(164), dp(82)));
        miniPreview.findViewById(R.id.mini_graph).setOnClickListener(v -> refresh());
        button(root, "Add Contributions", v -> pin(CalendarWidget.class));
        text(root, "Only the squares: 26 weeks of your GitHub activity. Tap to refresh. Brighter means more contributions; outlines mean no data. A dimmed grid is cached after a failed update.", 14, "#A0A0A0");

        text(root, "GitHub streak · 1 × 1", 18, "#E0E0E0");
        streakPreview = getLayoutInflater().inflate(R.layout.streak_widget, root, false);
        root.addView(streakPreview, new LinearLayout.LayoutParams(dp(82), dp(82)));
        streakPreview.setOnClickListener(v -> refresh());
        button(root, "Add GitHub streak", v -> pin(StreakWidget.class));
        text(root, "Consecutive days with GitHub contributions. Today's empty day does not break yesterday's streak. A + means the available history only proves a minimum.", 14, "#A0A0A0");
        text(root, "Code / Life · 2 × 1", 18, "#E0E0E0");
        modePreview = getLayoutInflater().inflate(R.layout.modes_widget, root, false);
        root.addView(modePreview, new LinearLayout.LayoutParams(dp(164), dp(82)));
        modePreview.findViewById(R.id.dev_button).setOnClickListener(v -> mode(true));
        modePreview.findViewById(R.id.life_button).setOnClickListener(v -> mode(false));
        button(root, "Add Code / Life", v -> pin(ModeWidget.class));
        modeStatus = text(root, "", 14, "#E0E0E0");
        access = button(root, "Allow Do Not Disturb access", v -> {
            try { startActivity(new Intent(Settings.ACTION_NOTIFICATION_POLICY_ACCESS_SETTINGS)); }
            catch (RuntimeException e) { Toast.makeText(this, "Open Android Settings and allow Do Not Disturb access for LetWidgets.", Toast.LENGTH_LONG).show(); }
        });
        button(root, "Open Android Modes", v -> {
            try { startActivity(new Intent("android.settings.ZEN_MODE_SETTINGS")); }
            catch (RuntimeException e) { startActivity(new Intent(Settings.ACTION_SETTINGS)); }
        });
        text(root, "Code suppresses notification sounds, vibration and visual interruptions. Music, videos, games, alarms and calls remain allowed. Code and Life never change volume sliders or the ringer setting. Allow Do Not Disturb access once, then tap Code.", 14, "#A0A0A0");
        text(root, "Life turns off this app's notification suppression. Other Android modes and DND bypass exceptions remain controlled by Android. If version 4.0 previously muted your audio, restore volume with Android's volume controls; this version does not adjust it.", 14, "#A0A0A0");
        text(root, "GitHub calendars refresh about every 30 minutes; Android may delay updates to save battery. Manual refresh has a 15-second cooldown. Server checks only open a TCP connection to your configured endpoint, without logging in. An open port does not guarantee service health. No ads or analytics.", 13, "#A0A0A0");
    }
    private void pin(Class<?> provider) {
        AppWidgetManager manager = AppWidgetManager.getInstance(this);
        if (manager.isRequestPinAppWidgetSupported()) manager.requestPinAppWidget(new ComponentName(this, provider), null, null);
        else Toast.makeText(this, "Long-press the home screen → Widgets → LetWidgets", Toast.LENGTH_LONG).show();
    }
    private void mode(boolean dev) { startActivity(new Intent(this, ModeActionActivity.class).setAction(dev ? "DEV" : "LIFE")); }
    private Button button(LinearLayout root, String title, View.OnClickListener action) {
        return PhotoUi.button(this, root, title, action);
    }
    private TextView text(LinearLayout root, String value, int size, String color) {
        TextView v = new TextView(this); v.setText(value); v.setTextSize(size); v.setTextColor(Color.parseColor(color));
        v.setPadding(0, dp(10), 0, dp(8)); root.addView(v); return v;
    }
    private void refresh() { RefreshJob.request(this); Toast.makeText(this, "Refresh requested", Toast.LENGTH_SHORT).show(); }
    private void render() {
        if (preview == null) return;
        UserConfig config = AppSettings.read(this).user;
        SharedPreferences p = StatusWidget.prefs(this);
        ((TextView)preview.findViewById(R.id.github_link)).setText(config.username.isEmpty() ? "Set up GitHub" : config.username);
        ((TextView)preview.findViewById(R.id.server_address)).setText(config.endpoint());
        ((ImageView)preview.findViewById(R.id.contributions)).setImageBitmap(ContributionGraph.bitmap(p.getString("calendar", "")));
        ((TextView)preview.findViewById(R.id.github_time)).setText(StatusWidget.githubTime(p));
        ((TextView)preview.findViewById(R.id.server)).setText(config.host.isEmpty() ? "Set up" : StatusWidget.server(p));
        ((TextView)preview.findViewById(R.id.server_time)).setText(StatusWidget.serverTime(p));
        ((ImageView)miniPreview.findViewById(R.id.mini_graph)).setImageBitmap(ContributionGraph.mini(p.getString("calendar", ""), !p.getString("github_error", "").isEmpty()));
        ((TextView)streakPreview.findViewById(R.id.streak_number)).setText(config.username.isEmpty() ? "—" : StreakWidget.result(p).display());
        ((TextView)streakPreview.findViewById(R.id.streak_detail)).setText(config.username.isEmpty() ? "Set up" : StreakWidget.caption(p));
        modeStatus.setText(ModeController.status(this));
        access.setText(ModeController.hasAccess(this) ? "Manage Do Not Disturb access" : "Allow Do Not Disturb access");
        modePreview.findViewById(R.id.dev_button).setBackgroundResource(ModeController.devActive(this) ? R.drawable.mode_active : R.drawable.mode_idle);
        modePreview.findViewById(R.id.life_button).setBackgroundResource(ModeController.lifeActive(this) ? R.drawable.mode_active : R.drawable.mode_idle);
    }
    private void renderPhotoPreview() {
        java.util.List<java.io.File> photos = PhotoStore.files(this);
        photoPreview.findViewById(R.id.photo_empty).setVisibility(photos.isEmpty() ? View.VISIBLE : View.GONE);
        int generation = ++photoPreviewGeneration;
        photoPreview.findViewById(R.id.photo_touch_zones).setVisibility(photos.isEmpty() ? View.GONE : View.VISIBLE);
        if (photos.isEmpty()) { ((ImageView) photoPreview.findViewById(R.id.photo)).setImageDrawable(null); return; }
        photoPreviewIndex = PhotoRotation.index(photoPreviewIndex, 0, photos.size());
        java.io.File file = photos.get(photoPreviewIndex);
        String shape = PhotoStore.prefs(this).getString("shape", "Rounded");
        boolean mono = PhotoStore.prefs(this).getBoolean("mono", true);
        PhotoRenderer.PREVIEWS.execute(() -> {
            try {
                android.graphics.Bitmap b = PhotoRenderer.render(file, 640, 460, shape, mono);
                runOnUiThread(() -> {
                    if (!isDestroyed() && generation == photoPreviewGeneration) {
                        ((ImageView) photoPreview.findViewById(R.id.photo)).setImageBitmap(b);
                        photoPreview.findViewById(R.id.photo_open).setOnClickListener(v -> startActivity(new Intent(this, PhotoViewerActivity.class).putExtra("photo", file.getName())));
                    } else b.recycle();
                });
            } catch (Exception | OutOfMemoryError ignored) {
                runOnUiThread(() -> {
                    if (!isDestroyed() && generation == photoPreviewGeneration) {
                        photoPreview.findViewById(R.id.photo_empty).setVisibility(View.VISIBLE);
                        photoPreview.findViewById(R.id.photo_open).setOnClickListener(v -> startActivity(new Intent(this, PhotoSettingsActivity.class)));
                    }
                });
            }
        });
    }
    @Override public void onStart() { super.onStart(); renderPhotoPreview();
        WidgetAppearance.preview(this,preview,"status"); WidgetAppearance.preview(this,miniPreview,"calendar");
        WidgetAppearance.preview(this,modePreview,"modes"); WidgetAppearance.preview(this,streakPreview,"streak"); handler.post(tick); RefreshJob.request(this); ModeWidget.render(this); }
    @Override public void onStop() { handler.removeCallbacks(tick); super.onStop(); }
}
