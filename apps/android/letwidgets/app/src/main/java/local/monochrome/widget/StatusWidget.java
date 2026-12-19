package local.monochrome.widget;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import android.widget.RemoteViews;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

public class StatusWidget extends AppWidgetProvider {
    static final String REFRESH = "local.monochrome.widget.REFRESH";
    static SharedPreferences prefs(Context c) { return AppSettings.cache(c, AppSettings.read(c)); }
    static String time(long t) { return t == 0 ? "—" : new SimpleDateFormat("dd MMM HH:mm", Locale.ENGLISH).format(new Date(t)); }
    static int[] ids(Context c) {
        return AppWidgetManager.getInstance(c).getAppWidgetIds(new ComponentName(c, StatusWidget.class));
    }
    static String githubTime(SharedPreferences p) {
        String err = p.getString("github_error", "");
        if (!p.contains("calendar")) return err.isEmpty() ? "GH · Not loaded" : "GH · Unavailable";
        return (err.isEmpty() ? "GH · " : "GH cached · ") + time(p.getLong("calendar_at", 0));
    }
    static String server(SharedPreferences p) {
        String s = p.getString("server_state", "unknown");
        if (s.equals("up")) return "Up · " + p.getLong("latency", 0) + " ms";
        if (s.equals("offline")) return "No network";
        if (s.equals("failed")) return "Unreachable";
        return "Not checked";
    }
    static String serverTime(SharedPreferences p) {
        long checked = p.getLong("server_at", 0);
        return checked == 0 ? "TCP · Not checked" : "TCP · " + time(checked);
    }

    static void render(Context c) {
        synchronized (AppSettings.LOCK) { renderLocked(c); }
    }
    private static void renderLocked(Context c) {
        AppSettings.Snapshot snapshot = AppSettings.read(c);
        UserConfig config = snapshot.user;
        SharedPreferences p = AppSettings.cache(c, snapshot);
        RemoteViews v = new RemoteViews(c.getPackageName(), R.layout.widget);
        v.setTextViewText(R.id.github_link, config.username.isEmpty() ? "Set up GitHub" : config.username);
        v.setTextViewText(R.id.server_address, config.endpoint());
        v.setImageViewBitmap(R.id.contributions, ContributionGraph.bitmap(p.getString("calendar", "")));
        v.setTextViewText(R.id.github_time, githubTime(p));
        v.setTextViewText(R.id.server, config.host.isEmpty() ? "Set up" : server(p));
        v.setTextViewText(R.id.server_time, serverTime(p));
        Intent refresh = new Intent(c, StatusWidget.class).setAction(REFRESH);
        v.setOnClickPendingIntent(R.id.refresh, PendingIntent.getBroadcast(c, 1, refresh, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE));
        Intent link = config.username.isEmpty() ? new Intent(c, SettingsActivity.class) : new Intent(Intent.ACTION_VIEW, Uri.parse("https://github.com/" + config.username));
        PendingIntent profile = PendingIntent.getActivity(c, 2, link, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        v.setOnClickPendingIntent(R.id.github_link, profile);
        v.setOnClickPendingIntent(R.id.contributions, profile);
        v.setOnClickPendingIntent(R.id.server_address, PendingIntent.getActivity(c, 3, new Intent(c, SettingsActivity.class), PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE));
        WidgetAppearance.update(c, ids(c), v, "status");
        CalendarWidget.render(c);
        StreakWidget.render(c);
    }
    @Override public void onReceive(Context c, Intent i) {
        super.onReceive(c, i);
        if (REFRESH.equals(i.getAction())) RefreshJob.request(c);
    }
    @Override public void onUpdate(Context c, AppWidgetManager m, int[] ids) {
        render(c); RefreshJob.schedule(c); RefreshJob.request(c);
    }
    @Override public void onAppWidgetOptionsChanged(Context c, AppWidgetManager m, int id, android.os.Bundle options) { render(c); }
    @Override public void onEnabled(Context c) { RefreshJob.schedule(c); }
    @Override public void onDisabled(Context c) { if (CalendarWidget.ids(c).length + StreakWidget.ids(c).length == 0) RefreshJob.cancel(c); }
}
