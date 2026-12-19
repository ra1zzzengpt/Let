package local.monochrome.widget;

import android.app.job.JobInfo;
import android.app.job.JobParameters;
import android.app.job.JobScheduler;
import android.app.job.JobService;
import android.content.ComponentName;
import android.content.Context;
import android.content.SharedPreferences;
import android.net.ConnectivityManager;
import android.os.SystemClock;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.URL;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;


public class RefreshJob extends JobService {
    private static final int PERIODIC = 1101, MANUAL = 1102;
    private static final AtomicBoolean RUNNING = new AtomicBoolean(false);
    private static final AtomicBoolean AGAIN = new AtomicBoolean(false);
    private static final Object JOB_LOCK = new Object();
    private static final ExecutorService IO = Executors.newSingleThreadExecutor();
    private volatile boolean stopped;
    static void schedule(Context c) {
        JobScheduler j = c.getSystemService(JobScheduler.class);
        UserConfig config = AppSettings.read(c).user;
        if ((config.username.isEmpty() && config.host.isEmpty()) || StatusWidget.ids(c).length + CalendarWidget.ids(c).length + StreakWidget.ids(c).length == 0) { j.cancel(PERIODIC); return; }
        j.schedule(new JobInfo.Builder(PERIODIC, new ComponentName(c, RefreshJob.class))
            .setPeriodic(30 * 60 * 1000L).setPersisted(true).build());
    }
    static void request(Context c) { request(c, false); }
    static void request(Context c, boolean force) {
        UserConfig config = AppSettings.read(c).user;
        if (config.username.isEmpty() && config.host.isEmpty()) { StatusWidget.render(c); return; }
        synchronized (JOB_LOCK) {
        if (RUNNING.get()) { if (force) AGAIN.set(true); return; }
        long now = System.currentTimeMillis();
        SharedPreferences p = StatusWidget.prefs(c);
        if (!force && now - p.getLong("requested_at", 0) < 15000) return;
        int result = c.getSystemService(JobScheduler.class).schedule(new JobInfo.Builder(MANUAL,
            new ComponentName(c, RefreshJob.class)).setOverrideDeadline(0).build());
        if (result == JobScheduler.RESULT_SUCCESS) p.edit().putLong("requested_at", now).apply();
        }
    }
    static void cancel(Context c) {
        JobScheduler j = c.getSystemService(JobScheduler.class); j.cancel(PERIODIC); j.cancel(MANUAL);
    }
    @Override public boolean onStartJob(final JobParameters params) {
        synchronized (JOB_LOCK) {
            if (!RUNNING.compareAndSet(false, true)) return false;
        }
        stopped = false;
        IO.execute(new Runnable() { public void run() {
            try { refresh(); }
            finally {
                boolean again;
                synchronized (JOB_LOCK) { RUNNING.set(false); again = AGAIN.getAndSet(false); }
                if (!stopped) { StatusWidget.render(RefreshJob.this); jobFinished(params, false); }
                if (again) request(RefreshJob.this, true);
            }
        }});
        return true;
    }
    @Override public boolean onStopJob(JobParameters p) { stopped = true; return true; }
    private void publish(AppSettings.Snapshot config, java.util.function.Consumer<SharedPreferences.Editor> update) {
        synchronized (AppSettings.LOCK) {
            if (stopped || !AppSettings.current(this, config)) return;
            SharedPreferences.Editor editor = AppSettings.cache(this, config).edit();
            update.accept(editor); editor.apply();
        }
    }
    private void refresh() {
        final AppSettings.Snapshot config = AppSettings.read(this);
        final UserConfig user = config.user;
        SharedPreferences p = AppSettings.cache(this, config);
        ConnectivityManager cm = getSystemService(ConnectivityManager.class);
        if (cm == null || cm.getActiveNetwork() == null) {
            publish(config, e -> {
                if (!user.host.isEmpty()) e.putString("server_state", "offline").putLong("server_at", System.currentTimeMillis());
                if (!user.username.isEmpty()) e.putString("github_error", "No network");
            }); return;
        }
        if (!user.host.isEmpty()) {
            String state = "failed"; long latency = 0;
            try (Socket socket = new Socket()) {
                long start = SystemClock.elapsedRealtime();
                socket.connect(new InetSocketAddress(user.host, user.port), 4000);
                latency = SystemClock.elapsedRealtime() - start; state = "up";
            } catch (Exception ignored) { /* A failed connection is not proof the host is down. */ }
            final String result = state; final long elapsed = latency;
            publish(config, e -> e.putString("server_state", result).putLong("latency", elapsed).putLong("server_at", System.currentTimeMillis()));
            StatusWidget.render(this);
        }
        if (stopped || !AppSettings.current(this, config) || user.username.isEmpty()) return;
        if (System.currentTimeMillis() < p.getLong("calendar_retry_at", 0)) return;
        HttpURLConnection c = null;
        try {
            c = (HttpURLConnection) new URL("https://github.com/users/" + user.username + "/contributions").openConnection();
            c.setConnectTimeout(5000); c.setReadTimeout(5000);
            c.setRequestProperty("User-Agent", "LetWidgets/4.8");
            c.setRequestProperty("Accept", "text/html");
            if (p.contains("calendar_etag")) c.setRequestProperty("If-None-Match", p.getString("calendar_etag", ""));
            int status = c.getResponseCode();
            if (status == 304) {
                if (!p.contains("calendar")) throw new java.io.IOException("Missing cached calendar");
                publish(config, e -> e.putLong("calendar_at", System.currentTimeMillis()).putString("github_error", "")); return;
            }
            if (status != 200) {
                if (status == 403 || status == 429) {
                    long retry = System.currentTimeMillis() + 30 * 60 * 1000L;
                    try { retry = Math.max(retry, System.currentTimeMillis() + Math.min(86400L, Long.parseLong(c.getHeaderField("Retry-After"))) * 1000L); } catch (Exception ignored) {}
                    final long deadline = retry;
                    publish(config, e -> e.putLong("calendar_retry_at", deadline));
                }
                throw new java.io.IOException("GitHub HTTP " + status);
            }
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            try (InputStream in = c.getInputStream()) {
                byte[] b = new byte[4096]; int n;
                while ((n = in.read(b)) != -1) {
                    if (out.size() + n > 2097152) throw new java.io.IOException("GitHub response too large");
                    out.write(b, 0, n);
                }
            }
            final String calendar = Contributions.encode(Contributions.parse(out.toString("UTF-8")));
            final String etag = c.getHeaderField("ETag");
            publish(config, e -> {
                e.putString("calendar", calendar).putLong("calendar_at", System.currentTimeMillis()).putString("github_error", "").remove("calendar_retry_at");
                if (etag != null) e.putString("calendar_etag", etag); else e.remove("calendar_etag");
            });
        } catch (Exception error) {
            final String message = error.getMessage() != null && error.getMessage().startsWith("GitHub HTTP") ? error.getMessage() : "GitHub unavailable";
            publish(config, e -> e.putString("github_error", message));
        } finally { if (c != null) c.disconnect(); }
    }
}
