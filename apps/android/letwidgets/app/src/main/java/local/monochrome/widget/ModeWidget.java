package local.monochrome.widget;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.widget.RemoteViews;

public class ModeWidget extends AppWidgetProvider {
    static PendingIntent action(Context c, boolean dev) {
        Intent i = new Intent(c, ModeActionActivity.class).setAction(dev ? "DEV" : "LIFE");
        return PendingIntent.getActivity(c, dev ? 10 : 11, i, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }
    static void render(Context c) {
        ModeController.migratePolicy(c);
        AppWidgetManager manager = AppWidgetManager.getInstance(c);
        int[] ids = manager.getAppWidgetIds(new ComponentName(c, ModeWidget.class));
        if (ids.length == 0) return;
        RemoteViews v = new RemoteViews(c.getPackageName(), R.layout.modes_widget);
        v.setOnClickPendingIntent(R.id.dev_button, action(c, true));
        v.setOnClickPendingIntent(R.id.life_button, action(c, false));
        v.setInt(R.id.dev_button, "setBackgroundResource", ModeController.devActive(c) ? R.drawable.mode_active : R.drawable.mode_idle);
        v.setInt(R.id.life_button, "setBackgroundResource", ModeController.lifeActive(c) ? R.drawable.mode_active : R.drawable.mode_idle);
        v.setContentDescription(R.id.dev_button, "Code: suppress notification interruptions. Audio volumes are unchanged. " + ModeController.status(c));
        v.setContentDescription(R.id.life_button, "Life: stop suppressing notification interruptions. " + ModeController.status(c));
        WidgetAppearance.update(c, ids, v, "modes");
    }
    @Override public void onAppWidgetOptionsChanged(Context c, AppWidgetManager m, int id, android.os.Bundle options) { render(c); }
    @Override public void onUpdate(Context c, AppWidgetManager m, int[] ids) { render(c); }
    @Override public void onReceive(Context c, Intent i) { super.onReceive(c, i); render(c); }
}
