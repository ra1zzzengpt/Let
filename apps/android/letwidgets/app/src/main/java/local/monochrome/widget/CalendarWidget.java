package local.monochrome.widget;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.widget.RemoteViews;

public class CalendarWidget extends AppWidgetProvider {
    static int[] ids(Context c) {
        return AppWidgetManager.getInstance(c).getAppWidgetIds(new ComponentName(c, CalendarWidget.class));
    }
    static void render(Context c) {
        synchronized (AppSettings.LOCK) { renderLocked(c); }
    }
    private static void renderLocked(Context c) {
        int[] ids = ids(c);
        if (ids.length == 0) return;
        AppSettings.Snapshot snapshot = AppSettings.read(c);
        UserConfig config = snapshot.user;
        SharedPreferences p = AppSettings.cache(c, snapshot);
        RemoteViews v = new RemoteViews(c.getPackageName(), R.layout.calendar_widget);
        v.setImageViewBitmap(R.id.mini_graph, ContributionGraph.mini(p.getString("calendar", ""), !p.getString("github_error", "").isEmpty()));
        v.setContentDescription(R.id.mini_graph, "GitHub " + config.username + " contributions, 26 weeks. " + StatusWidget.githubTime(p) + ". Tap to refresh.");
        v.setOnClickPendingIntent(R.id.mini_graph, PendingIntent.getBroadcast(c, 1,
            new Intent(c, StatusWidget.class).setAction(StatusWidget.REFRESH), PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE));
        if (config.username.isEmpty()) v.setOnClickPendingIntent(R.id.mini_graph, PendingIntent.getActivity(c, 3, new Intent(c, SettingsActivity.class), PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE));
        WidgetAppearance.update(c, ids, v, "calendar");
    }
    @Override public void onUpdate(Context c, AppWidgetManager m, int[] ids) {
        render(c); RefreshJob.schedule(c); RefreshJob.request(c);
    }
    @Override public void onAppWidgetOptionsChanged(Context c, AppWidgetManager m, int id, android.os.Bundle options) { render(c); }
    @Override public void onEnabled(Context c) { RefreshJob.schedule(c); }
    @Override public void onDisabled(Context c) { if (StatusWidget.ids(c).length + StreakWidget.ids(c).length == 0) RefreshJob.cancel(c); }
}
