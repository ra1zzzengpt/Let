package local.let.island;

import android.app.*;
import android.content.*;
import android.content.res.Configuration;
import android.graphics.*;
import android.hardware.display.DisplayManager;
import android.os.*;
import android.provider.Settings;
import android.view.*;
import android.widget.Toast;
import static android.view.WindowManager.LayoutParams.*;
import static local.let.island.Card.Kind.*;

public final class IslandService extends Service implements IslandView.Host {
    static final String PREFS = "island", STOP = "stop", MINUTES = "minutes";
    static IslandService active; // Activity and notification listener share the main thread/process.
    private static final String CHANNEL = "overlay";
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Countdown timer = new Countdown();
    private final MediaIdle mediaIdle = new MediaIdle();
    private final Runnable collapse = () -> this.island.expand(false);
    private final Runnable tick = this::render;
    private final Runnable clear = this::clearFlash;
    private final SharedPreferences.OnSharedPreferenceChangeListener changed = (prefs, key) -> {
        if (Palette.SURFACE.equals(key) || Palette.ACCENT.equals(key) || Palette.MONO.equals(key))
            this.island.applyStyle(prefs);
        else configure();
    };
    private WindowManager windows;
    private int screenWidth, centerOffset;
    private WindowManager.LayoutParams params, touchParams;
    private View touchTarget;
    private boolean extendTouch, touchAttached;
    private SharedPreferences prefs;
    private IslandView island;
    private Player player;
    private boolean attached, listening, plugged, batteryKnown;
    private Card visible, flash;
    private long flashUntil;

    @Override public IBinder onBind(Intent intent) { return null; }

    @Override public void onCreate() {
        super.onCreate();
        NotificationManager nm = getSystemService(NotificationManager.class);
        nm.createNotificationChannel(new NotificationChannel(CHANNEL, "Let Island", NotificationManager.IMPORTANCE_LOW));
        Intent stop = new Intent(this, IslandService.class).setAction(STOP);
        PendingIntent settings = PendingIntent.getActivity(this, 0, new Intent(this, MainActivity.class), PendingIntent.FLAG_IMMUTABLE);
        startForeground(1, new Notification.Builder(this, CHANNEL)
                .setSmallIcon(R.drawable.status).setContentTitle(getString(R.string.running))
                .setContentIntent(settings).setOngoing(true).setOnlyAlertOnce(true)
                .addAction(new Notification.Action.Builder(null, getString(R.string.disable),
                        PendingIntent.getService(this, 0, stop, PendingIntent.FLAG_IMMUTABLE)).build()).build());
        if (!Settings.canDrawOverlays(this)) { fail(); return; }
        Context overlay = Build.VERSION.SDK_INT >= 31
                ? createWindowContext(getSystemService(DisplayManager.class).getDisplay(Display.DEFAULT_DISPLAY),
                                      TYPE_APPLICATION_OVERLAY, null) : this;
        windows = overlay.getSystemService(WindowManager.class);
        params = overlayParams();
        touchParams = overlayParams();
        prefs = getSharedPreferences(PREFS, MODE_PRIVATE);
        prefs.registerOnSharedPreferenceChangeListener(changed);
        island = new IslandView(overlay, this);
        island.applyStyle(prefs);
        island.setOnLongClickListener(v -> {
            island.expand(false);
            startActivity(new Intent(this, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            return true;
        });
        touchTarget = new View(overlay);
        touchTarget.setOnClickListener(v -> island.performClick());
        touchTarget.setOnLongClickListener(v -> island.performLongClick());
        player = new Player(this, this::render);
        active = this;
        configure();
        IntentFilter filter = new IntentFilter(Intent.ACTION_BATTERY_CHANGED);
        filter.addAction(Intent.ACTION_SCREEN_OFF);
        filter.addAction(Intent.ACTION_SCREEN_ON);
        filter.addAction(Intent.ACTION_USER_PRESENT);
        registerReceiver(events, filter);
        listening = true;
        mediaAccess(Alerts.allowed(this));
    }

    private static WindowManager.LayoutParams overlayParams() {
        WindowManager.LayoutParams params = new WindowManager.LayoutParams(1, 1, TYPE_APPLICATION_OVERLAY,
                FLAG_NOT_FOCUSABLE | FLAG_NOT_TOUCH_MODAL | FLAG_LAYOUT_IN_SCREEN, PixelFormat.TRANSLUCENT);
        params.gravity = Gravity.TOP | Gravity.CENTER_HORIZONTAL;
        if (Build.VERSION.SDK_INT >= 30) {
            params.setFitInsetsTypes(0);
            params.layoutInDisplayCutoutMode = LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS;
        } else if (Build.VERSION.SDK_INT >= 28) params.layoutInDisplayCutoutMode = LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
        return params;
    }

    @Override public int onStartCommand(Intent intent, int flags, int id) {
        if (active != this || intent == null || STOP.equals(intent.getAction())) { stopSelf(); return START_NOT_STICKY; }
        int minutes = intent.getIntExtra(MINUTES, 0);
        if (minutes > 0 && minutes <= 60) {
            timer.start(SystemClock.elapsedRealtime(), minutes * 60000L);
            clearFlash();
            island.expand(true);
        }
        return START_NOT_STICKY;
    }

    private void fail() {
        Toast.makeText(this, R.string.failed, Toast.LENGTH_LONG).show();
        stopSelf();
    }

    static boolean cameraMode(SharedPreferences prefs) {
        return prefs.getBoolean("camera", CameraPlacement.defaultFor(Build.MODEL));
    }

    private CameraPlacement cameraPosition(WindowInsets insets) {
        RectF lens = new RectF();
        int statusHeight = 0;
        if (Build.VERSION.SDK_INT >= 30) {
            statusHeight = insets.getInsetsIgnoringVisibility(WindowInsets.Type.statusBars()).top;
            DisplayCutout cutout = insets.getDisplayCutout();
            if (cutout == null) {
                Display display = getSystemService(DisplayManager.class).getDisplay(Display.DEFAULT_DISPLAY);
                if (display != null) cutout = display.getCutout();
            }
            if (cutout != null) {
                lens.set(cutout.getBoundingRectTop());
                // The safety rectangle can include padding all the way to y=0. On
                // Pixel use the actual hole path, not the centre of that padding.
                if (Build.VERSION.SDK_INT >= 31) {
                    Path path = cutout.getCutoutPath();
                    if (path != null && !path.isEmpty()) {
                        RectF bounds = new RectF();
                        path.computeBounds(bounds, true);
                        if (bounds.bottom <= island.dp(56) && bounds.width() <= island.dp(48)) lens.set(bounds);
                    }
                }
            }
        }
        return CameraPlacement.align(island.getResources().getDisplayMetrics().density, screenWidth,
                statusHeight, lens.left, lens.top, lens.right, lens.bottom,
                prefs.getInt("cameraX", 0), prefs.getInt("cameraY", 0));
    }

    private void configure() {
        screenWidth = getResources().getDisplayMetrics().widthPixels;
        WindowInsets insets = null;
        if (Build.VERSION.SDK_INT >= 30) {
            WindowMetrics metrics = windows.getCurrentWindowMetrics();
            screenWidth = metrics.getBounds().width();
            insets = metrics.getWindowInsets();
        }
        CameraPlacement camera = cameraMode(prefs) ? cameraPosition(insets) : null;
        params.y = camera == null ? island.dp(prefs.getInt("top", 38)) : camera.top;
        centerOffset = camera == null ? island.dp(prefs.getInt("offset", 0)) : camera.x;
        touchParams.height = camera == null ? 0 : camera.touchExtension(island.dp(20));
        extendTouch = touchParams.height > 0 && prefs.getBoolean("grip", true);
        if (extendTouch) {
            touchParams.x = camera.x;
            touchParams.y = camera.touchTop();
            touchParams.width = island.dp(64);
            if (touchAttached) windows.updateViewLayout(touchTarget, touchParams);
        }
        island.configure(screenWidth - island.dp(24), prefs.getInt("width", 136), camera);
        render();
    }

    @Override public void onConfigurationChanged(Configuration configuration) {
        super.onConfigurationChanged(configuration);
        if (active == this) configure();
    }

    private final BroadcastReceiver events = new BroadcastReceiver() {
        @Override public void onReceive(Context c, Intent event) {
            if (Intent.ACTION_BATTERY_CHANGED.equals(event.getAction())) {
                boolean power = event.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0) != 0;
                if (batteryKnown && power && !plugged && unlocked()) {
                    int value = event.getIntExtra(BatteryManager.EXTRA_LEVEL, 0)*100 /
                            Math.max(1, event.getIntExtra(BatteryManager.EXTRA_SCALE, 100));
                    flash(new Card(CHARGE, getString(R.string.charging), value + "%", null, false, value/100f));
                } else if (!power && flash != null && flash.kind == CHARGE) clearFlash();
                plugged = power;
                batteryKnown = true;
            } else {
                if (Intent.ACTION_SCREEN_OFF.equals(event.getAction())) {
                    island.expand(false);
                    flash = null;
                }
                render();
            }
        }
    };

    private boolean unlocked() {
        return getSystemService(PowerManager.class).isInteractive() && !getSystemService(KeyguardManager.class).isKeyguardLocked();
    }

    void mediaAccess(boolean allowed) {
        if (allowed) player.connect();
        else player.disconnect();
    }

    private void flash(Card state) {
        // Charging stays compact, even when replacing an expanded player.
        boolean compact = state.kind == CHARGE;
        if (compact) island.expand(false);
        flash = state;
        flashUntil = SystemClock.elapsedRealtime()+4300;
        handler.removeCallbacks(clear);
        handler.postDelayed(clear, 4300);
        render();
        if (!compact) island.expand(true);
    }

    private void clearFlash() {
        handler.removeCallbacks(clear);
        flash = null;
        island.expand(false);
        render();
    }

    private void render() {
        handler.removeCallbacks(tick);
        if (active != this) return;
        // Playback can pause or resume behind another card, or while the phone is locked.
        long now = SystemClock.elapsedRealtime();
        Card media = player.card();
        mediaIdle.update(now, media != null, media != null && media.playing);
        if (!unlocked() || getResources().getConfiguration().orientation == Configuration.ORIENTATION_LANDSCAPE) {
            detach();
            return;
        }
        if (!Settings.canDrawOverlays(this)) { fail(); return; }
        if (timer.active() && timer.remaining(now) == 0) {
            timer.stop();
            flash(new Card(DONE, getString(R.string.timer_end), "0:00", null, false, 0));
            return;
        }
        if (flash != null && now >= flashUntil) flash = null;
        Card next = flash;
        if (next == null && timer.active()) {
            next = new Card(TIMER, getString(R.string.timer), Countdown.format(timer.remaining(now)),
                    null, timer.running(), timer.fraction(now));
        }
        if (next == null) {
            long left = mediaIdle.remaining(now, prefs.getInt(MediaIdle.KEY, MediaIdle.DEFAULT_SECONDS));
            if (left == 0 || (media == null && prefs.getBoolean("hide", false))) {
                detach();
                return;
            }
            if (left > 0) handler.postDelayed(tick, left);
            next = media != null ? media : new Card(IDLE, "Let Island", getString(R.string.standby), null, false, 0);
        }
        visible = next;
        island.show(visible);
        if (!attached) {
            // A detach may have interrupted a resize animation half-way through.
            island.finishMorph();
            try {
                windows.addView(island, params);
                attached = true;
            } catch (WindowManager.BadTokenException | SecurityException denied) { fail(); return; }
        }
        // Android owns status-bar touches. Limit the transparent extension to the
        // centre rather than intercepting the full width of the toolbar below it.
        if (extendTouch && !island.expanded()) {
            touchTarget.setContentDescription(island.getContentDescription());
            if (!touchAttached) {
                try {
                    windows.addView(touchTarget, touchParams);
                    touchAttached = true;
                } catch (WindowManager.BadTokenException | SecurityException denied) { fail(); return; }
            }
        } else removeTouchTarget();
        if (timer.running()) handler.postDelayed(tick, (timer.remaining(now) - 1) % 1000 + 1);
        else if (island.expanded() && visible.playing) handler.postDelayed(tick, 1000);
    }

    @Override public void resize(int width, int height) {
        params.width = width;
        params.height = height;
        int max = Math.max(0, (screenWidth - width)/2 - island.dp(4));
        params.x = Math.min(max, Math.max(-max, centerOffset));
        if (attached) windows.updateViewLayout(island, params);
    }

    @Override public void expanded(boolean open) {
        handler.removeCallbacks(collapse);
        if (open) handler.postDelayed(collapse, 8000);
        else if (flash != null) {
            flash = null;
            handler.removeCallbacks(clear);
        }
        render();
    }

    @Override public void dismiss() { if (flash != null) clearFlash(); }

    @Override public void action(Card.Action action) {
        if (visible.kind == TIMER) {
            if (action == Card.Action.STOP) { timer.stop(); clearFlash(); return; }
            if (timer.active()) {
                long now = SystemClock.elapsedRealtime();
                if (timer.remaining(now) > 0) timer.toggle(now);
            }
        } else if (visible.kind == MEDIA) player.action(action);
        expanded(true);
    }

    private void removeTouchTarget() {
        if (touchAttached) {
            touchAttached = false;
            windows.removeView(touchTarget);
        }
    }

    private void detach() {
        handler.removeCallbacks(collapse);
        removeTouchTarget();
        if (attached) {
            attached = false;
            windows.removeViewImmediate(island);
        }
    }

    @Override public void onDestroy() {
        active = null;
        if (listening) unregisterReceiver(events);
        if (prefs != null) prefs.unregisterOnSharedPreferenceChangeListener(changed);
        if (player != null) player.disconnect();
        handler.removeCallbacksAndMessages(null);
        detach();
        stopForeground(STOP_FOREGROUND_REMOVE);
        super.onDestroy();
    }
}
