package local.let.island;

import android.app.NotificationManager;
import android.content.ComponentName;
import android.content.Context;
import android.os.Build;
import android.provider.Settings;
import android.service.notification.NotificationListenerService;

/** Keep the existing component name for media session access. No notification callbacks. */
public final class Alerts extends NotificationListenerService {
    static boolean allowed(Context context) {
        ComponentName name = new ComponentName(context, Alerts.class);
        if (Build.VERSION.SDK_INT >= 27)
            return context.getSystemService(NotificationManager.class).isNotificationListenerAccessGranted(name);
        String enabled = Settings.Secure.getString(context.getContentResolver(), "enabled_notification_listeners");
        if (enabled != null) for (String entry : enabled.split(":"))
            if (name.equals(ComponentName.unflattenFromString(entry))) return true;
        return false;
    }

    @Override public void onListenerConnected() {
        if (IslandService.active != null) IslandService.active.mediaAccess(true);
    }

    @Override public void onListenerDisconnected() {
        if (IslandService.active != null) IslandService.active.mediaAccess(false);
    }
}
