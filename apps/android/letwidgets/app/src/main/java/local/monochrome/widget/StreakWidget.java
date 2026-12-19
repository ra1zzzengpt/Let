package local.monochrome.widget;

import android.app.PendingIntent;
import android.appwidget.*;
import android.content.*;
import android.os.Bundle;
import android.widget.RemoteViews;
import java.time.LocalDate;

public class StreakWidget extends AppWidgetProvider {
    static int[] ids(Context c) { return AppWidgetManager.getInstance(c).getAppWidgetIds(new ComponentName(c,StreakWidget.class)); }
    static Streak.Result result(SharedPreferences p) { return Streak.count(Contributions.decode(p.getString("calendar","")),LocalDate.now()); }
    static String detail(SharedPreferences p) {
        Streak.Result result=result(p);
        if(result.days<0) return "Awaiting current data";
        return (result.days==1?"day in a row":"days in a row")+(result.lowerBound?" · at least":"")+
            (!p.getString("github_error","").isEmpty()?" · cached":"");
    }
    static String caption(SharedPreferences p) {
        Streak.Result result=result(p);
        if(result.days<0) return "No data";
        if(!p.getString("github_error", "").isEmpty()) return "cached";
        return result.days==1 ? "day" : "days";
    }
    static void render(Context c) {
        synchronized(AppSettings.LOCK) {
            SharedPreferences p=StatusWidget.prefs(c);String username=AppSettings.read(c).user.username;
            RemoteViews v=new RemoteViews(c.getPackageName(),R.layout.streak_widget);
            v.setTextViewText(R.id.streak_number,username.isEmpty()?"—":result(p).display());
            v.setTextViewText(R.id.streak_detail,username.isEmpty()?"Set up":caption(p));
            v.setContentDescription(R.id.widget_content,"GitHub streak. "+result(p).display()+" "+detail(p)+". "+StatusWidget.githubTime(p)+". Tap to refresh.");
            PendingIntent click=username.isEmpty()?PendingIntent.getActivity(c,3,new Intent(c,SettingsActivity.class),PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE):
                PendingIntent.getBroadcast(c,1,new Intent(c,StatusWidget.class).setAction(StatusWidget.REFRESH),PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);
            v.setOnClickPendingIntent(R.id.widget_content,click);
            WidgetAppearance.update(c,ids(c),v,"streak");
        }
    }
    @Override public void onUpdate(Context c,AppWidgetManager m,int[] ids) {render(c);RefreshJob.schedule(c);RefreshJob.request(c);}
    @Override public void onAppWidgetOptionsChanged(Context c,AppWidgetManager m,int id,Bundle options) {render(c);}
    @Override public void onEnabled(Context c) {RefreshJob.schedule(c);}
    @Override public void onDisabled(Context c) {if(StatusWidget.ids(c).length+CalendarWidget.ids(c).length==0)RefreshJob.cancel(c);}
}
