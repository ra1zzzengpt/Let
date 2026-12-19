package local.monochrome.widget;
import android.content.Context;
import android.content.SharedPreferences;

// These collaborators deliberately perform no UI, network or scheduling work.
class StatusWidget { static int[] ids(Context c){return new int[0];} static void render(Context c){} }
class StreakWidget { static int[] ids(Context c){return new int[0];} }
class CalendarWidget { static int[] ids(Context c){return new int[0];} }
class RefreshJob { static void schedule(Context c){} static void request(Context c,boolean force){} }

public class AppSettingsTest {
    static int checks;
    static void check(boolean condition) { checks++;if (!condition)throw new AssertionError("Check "+checks); }
    public static void main(String[] args) {
        Context fresh=new Context();
        AppSettings.Snapshot first=AppSettings.read(fresh);
        check(first.user.username.isEmpty() && first.user.host.isEmpty());
        check(first.user.port==22);
        SharedPreferences old=AppSettings.cache(fresh,first);
        old.edit().putString("calendar","old account data").putString("calendar_etag","old etag").commit();
        // Even a cleanup failure must not mix account data after the settings commit.
        fresh.failDeletion=true;
        AppSettings.save(fresh,new UserConfig("octocat","example.org","443"));
        AppSettings.Snapshot second=AppSettings.read(fresh);
        check(second.user.username.equals("octocat") && second.user.port==443);
        check(!AppSettings.current(fresh,first) && AppSettings.current(fresh,second));
        check(!AppSettings.cache(fresh,second).contains("calendar"));
        check(!AppSettings.cache(fresh,second).contains("calendar_etag"));
        old.edit().putString("calendar","late response from previous request").commit();
        check(!AppSettings.cache(fresh,second).contains("calendar"));
        AppSettings.save(fresh,new UserConfig("","",""));
        AppSettings.Snapshot blank=AppSettings.read(fresh);
        check(blank.user.username.isEmpty() && blank.user.host.isEmpty());
        check(!AppSettings.current(fresh,second));
        check(blank.revision>second.revision);
        Context upgrade=new Context();
        upgrade.getSharedPreferences("snapshot",0).edit().putLong("requested_at",1).putString("calendar","legacy data").commit();
        AppSettings.Snapshot legacy=AppSettings.read(upgrade);
        check(legacy.user.username.equals("ra1zzzengpt") && legacy.user.port==2222);
        check(AppSettings.cache(upgrade,legacy).getString("calendar","").equals("legacy data"));
        AppSettings.save(upgrade,new UserConfig("another-user","new.example.org","22"));
        check(AppSettings.read(upgrade).user.username.equals("another-user"));
        check(!AppSettings.cache(upgrade,AppSettings.read(upgrade)).contains("calendar"));
        System.out.println("AppSettingsTest: "+checks+" checks passed (fresh install, migration, account switch, late cache writes)");
    }
}
