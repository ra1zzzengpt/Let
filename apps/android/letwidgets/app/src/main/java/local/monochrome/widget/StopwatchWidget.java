package local.monochrome.widget;

import android.app.PendingIntent;
import android.appwidget.*;
import android.content.*;
import android.os.SystemClock;
import android.provider.Settings;
import android.text.format.DateUtils;
import android.view.View;
import android.widget.RemoteViews;

public class StopwatchWidget extends SizedWidget {
    private static final String TOGGLE="let.timer.toggle",RESET="let.timer.reset",LAP="let.timer.lap";
    private static SharedPreferences prefs(Context c,int id){return c.getSharedPreferences("stopwatch_"+id,0);}
    private static int boot(Context c){return Settings.Global.getInt(c.getContentResolver(),Settings.Global.BOOT_COUNT,-1);}
    private static StopwatchState read(Context c,int id){
        SharedPreferences p=prefs(c,id);StopwatchState s=new StopwatchState();
        s.elapsed=p.getLong("elapsed",0);s.started=p.getLong("started",-1);
        s.lastLap=p.getLong("lastLap",0);s.laps=p.getInt("laps",0);
        if(s.running() && p.getInt("boot",-2)!=boot(c))s.reset();
        return s;
    }
    @Override public void onReceive(Context c,Intent intent){
        String action=intent.getAction();
        if(!TOGGLE.equals(action)&&!RESET.equals(action)&&!LAP.equals(action)){super.onReceive(c,intent);return;}
        int id=intent.getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,-1);
        AppWidgetProviderInfo info=AppWidgetManager.getInstance(c).getAppWidgetInfo(id);
        if(info==null||!info.provider.equals(new ComponentName(c,getClass())))return;
        StopwatchState s=read(c,id);long now=SystemClock.elapsedRealtime();
        if(TOGGLE.equals(action))s.toggle(now);else if(RESET.equals(action))s.reset();else s.lap(now);
        prefs(c,id).edit().putLong("elapsed",s.elapsed).putLong("started",s.started).putInt("boot",boot(c))
            .putLong("lastLap",s.lastLap).putInt("laps",s.laps).apply();
        render(c,id);
    }
    private PendingIntent button(Context c,int id,String action){
        Intent intent=new Intent(c,getClass()).setAction(action).putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,id);
        return PendingIntent.getBroadcast(c,id,intent,PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
    }
    @Override RemoteViews views(Context c,int id,int w,int h){
        StopwatchState s=read(c,id);RemoteViews v=new RemoteViews(c.getPackageName(),R.layout.stopwatch);
        v.setChronometer(R.id.running_time,s.started-s.elapsed,null,s.running());
        v.setViewVisibility(R.id.running_time,s.running()?View.VISIBLE:View.GONE);
        v.setViewVisibility(R.id.paused_time,s.running()?View.GONE:View.VISIBLE);
        v.setTextViewText(R.id.paused_time,DateUtils.formatElapsedTime(s.elapsed/1000));
        v.setImageViewResource(R.id.toggle_time,s.running()?R.drawable.ic_pause:R.drawable.ic_play_arrow);
        v.setContentDescription(R.id.toggle_time,s.running()?"Pause":"Start");
        v.setTextViewText(R.id.lap_time,s.laps==0?"":"Lap "+s.laps+"  ·  "+DateUtils.formatElapsedTime(s.lastLap/1000));
        v.setOnClickPendingIntent(R.id.toggle_time,button(c,id,TOGGLE));
        v.setOnClickPendingIntent(R.id.reset_time,button(c,id,RESET));
        v.setOnClickPendingIntent(R.id.mark_time,button(c,id,LAP));
        return v;
    }
    @Override public void onDeleted(Context c,int[] ids){for(int id:ids)prefs(c,id).edit().clear().apply();}
}
