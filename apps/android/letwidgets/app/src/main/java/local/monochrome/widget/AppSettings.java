package local.monochrome.widget;

import android.content.Context;
import android.content.SharedPreferences;

final class AppSettings {
    static final Object LOCK = new Object();
    static final class Snapshot {
        final UserConfig user;
        final long revision;
        Snapshot(UserConfig user, long revision) { this.user=user; this.revision=revision; }
    }
    private static SharedPreferences prefs(Context c) { return c.getSharedPreferences("user_settings", Context.MODE_PRIVATE); }
    static Snapshot read(Context c) {
        synchronized (LOCK) {
            SharedPreferences p = prefs(c);
            if (!p.contains("schema")) {
                // Older APKs always used the author's profile. Preserve it only on an
                // actual upgrade with existing data; fresh installs make no such requests.
                SharedPreferences old = c.getSharedPreferences("snapshot", Context.MODE_PRIVATE);
                boolean upgrade = old.contains("requested_at") || old.contains("calendar") || old.contains("server_at");
                if (!p.edit().putInt("schema", 1).putString("username", upgrade ? "ra1zzzengpt" : "")
                    .putString("host", upgrade ? "109.230.160.49" : "").putInt("port", upgrade ? 2222 : 22).commit())
                    throw new IllegalStateException("Could not initialize settings.");
            }
            return new Snapshot(new UserConfig(p.getString("username", ""), p.getString("host", ""),
                Integer.toString(p.getInt("port", 22))), p.getLong("revision", 0));
        }
    }
    static void save(Context c, UserConfig user) {
        synchronized (LOCK) {
            Snapshot previous = read(c);
            long revision = previous.revision + 1;
            if (!prefs(c).edit().putInt("schema",1).putString("username",user.username)
                .putString("host",user.host).putInt("port",user.port).putLong("revision",revision).commit())
                throw new IllegalStateException("Could not save settings.");
            // Separate cache namespaces keep old results out even if the process dies
            // between saving the settings and cleaning up the previous cache.
            c.deleteSharedPreferences(cacheName(previous));
        }
        StatusWidget.render(c);
        if (StatusWidget.ids(c).length + CalendarWidget.ids(c).length + StreakWidget.ids(c).length > 0) RefreshJob.schedule(c);
        RefreshJob.request(c, true);
    }
    private static String cacheName(Snapshot config) {
        return config.revision == 0 ? "snapshot" : "snapshot_" + config.revision;
    }
    static SharedPreferences cache(Context c, Snapshot config) {
        return c.getSharedPreferences(cacheName(config), Context.MODE_PRIVATE);
    }
    static boolean current(Context c, Snapshot snapshot) { return read(c).revision == snapshot.revision; }
}
