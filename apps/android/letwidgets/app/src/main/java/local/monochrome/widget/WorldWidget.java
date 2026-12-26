package local.monochrome.widget;

import android.appwidget.*;
import android.content.*;
import android.view.View;
import android.widget.RemoteViews;

public class WorldWidget extends SizedWidget {
    static final String DEFAULTS="Europe/London,Europe/Paris,Asia/Tokyo,Australia/Sydney";
    private static final int[] ZONES={R.id.zone0,R.id.zone1,R.id.zone2,R.id.zone3};
    private static final int[] NAMES={R.id.place0,R.id.place1,R.id.place2,R.id.place3};
    private static final int[] TIMES={R.id.time0,R.id.time1,R.id.time2,R.id.time3};
    private static final int[] DAYS={R.id.day0,R.id.day1,R.id.day2,R.id.day3};
    static boolean owns(Context c,int id){
        AppWidgetProviderInfo info=AppWidgetManager.getInstance(c).getAppWidgetInfo(id);
        return info!=null && info.provider.equals(new ComponentName(c,WorldWidget.class));
    }
    static SharedPreferences prefs(Context c){return c.getSharedPreferences("world",0);}
    static String[] zones(Context c,int id){return prefs(c).getString("zones"+id,DEFAULTS).split(",");}
    @Override RemoteViews views(Context c,int id,int w,int h){
        RemoteViews v=new RemoteViews(c.getPackageName(),R.layout.world);
        String[] zones=zones(c,id);
        v.setViewVisibility(R.id.world_row1,zones.length>2?View.VISIBLE:View.GONE);
        for(int i=0;i<4;i++){
            v.setViewVisibility(ZONES[i],i<zones.length?View.VISIBLE:View.GONE);
            if(i>=zones.length)continue;
            String zone=zones[i];
            v.setTextViewText(NAMES[i],zone.substring(zone.lastIndexOf('/')+1).replace('_',' '));
            v.setString(TIMES[i],"setTimeZone",zone);
            v.setString(DAYS[i],"setTimeZone",zone);
            v.setViewVisibility(DAYS[i],zones.length>2 && h<125?View.GONE:View.VISIBLE);
        }
        v.setOnClickPendingIntent(R.id.time_root,WeatherWidget.activity(c,id,WorldSettingsActivity.class));
        return v;
    }
    @Override public void onDeleted(Context c,int[] ids){for(int id:ids)prefs(c).edit().remove("zones"+id).apply();}
}
