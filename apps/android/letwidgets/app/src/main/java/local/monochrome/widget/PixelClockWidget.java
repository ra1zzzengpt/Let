package local.monochrome.widget;
import android.app.AlarmManager;
import android.app.PendingIntent;
import java.time.ZonedDateTime;
import android.appwidget.*;
import android.content.*;
import android.os.Bundle;
import android.util.TypedValue;
import android.widget.RemoteViews;
/** Native clock views tick inside the launcher, including after this app's process exits. */
public class PixelClockWidget extends AppWidgetProvider {
    static android.content.SharedPreferences prefs(Context c){return c.getSharedPreferences("clocks",0);}
    static boolean owns(Context c,int id){AppWidgetProviderInfo i=AppWidgetManager.getInstance(c).getAppWidgetInfo(id);return i!=null&&(i.provider.equals(new ComponentName(c,PixelClockWidget.class))||i.provider.equals(new ComponentName(c,IosClockWidget.class)));}
    static boolean digital(Context c,int id){AppWidgetProviderInfo i=AppWidgetManager.getInstance(c).getAppWidgetInfo(id);return i!=null&&i.provider.equals(new ComponentName(c,IosClockWidget.class));}
    static String shape(Context c,int id) {
        if (digital(c,id)) return prefs(c).getString(id+"shape", "Rounded");
        String saved = prefs(c).getString(id+"style", "");
        String shape = prefs(c).getString(id+"shape", ClockStyle.restore(saved).shape);
        return "Minimal".equals(saved) && "Circle".equals(shape) ? "Scallop" : shape;
    }
    static ClockStyle style(Context c,int id) { return ClockStyle.restore(prefs(c).getString(id+"style", "")); }
    static RemoteViews views(Context c,int id,int w,int h) {
        boolean digital=digital(c,id);String shape=shape(c,id);
        RemoteViews v;
        if(digital) {
            boolean panel=prefs(c).getBoolean(id+"panel",false);float d=c.getResources().getDisplayMetrics().density;
            int[] inset=panel?WidgetAppearance.padding(shape,"clock",w,h,1):new int[]{4,4};
            ClockTypography.Fit fit=ClockTypography.fit(c,w-2*inset[0],h-2*inset[1]);
            v=new RemoteViews(c.getPackageName(),fit.layout());
            v.setImageViewBitmap(R.id.clock_surface,panel?WidgetAppearance.remoteSurface(shape,w,h):null);
            v.setViewPadding(R.id.clock_digits,Math.round(inset[0]*d),Math.round(inset[1]*d),Math.round(inset[0]*d),Math.round(inset[1]*d));
            v.setTextViewTextSize(R.id.clock_digits,TypedValue.COMPLEX_UNIT_DIP,fit.size);
            v.setFloat(R.id.clock_digits,"setTextScaleX",fit.scale);
        } else {
            v=ClockFace.analog(c,style(c,id),shape);
        }
        v.setOnClickPendingIntent(R.id.clock_root,PendingIntent.getActivity(c,0,new Intent(c,AlarmActivity.class),PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE));return v;
    }
    static void render(Context c,int id) {
        if (!owns(c,id)) return;
        if (digital(c,id)) WidgetSizes.update(c,id,(w,h)->views(c,id,w,h));
        else AppWidgetManager.getInstance(c).updateAppWidget(id,views(c,id,0,0));
    }
    static void refresh(Context c){for(Class<?> cls:new Class<?>[]{PixelClockWidget.class,IosClockWidget.class})for(int id:AppWidgetManager.getInstance(c).getAppWidgetIds(new ComponentName(c,cls)))render(c,id);}
    private static final String MIDNIGHT = "local.monochrome.widget.CLOCK_DATE";
    // One non-waking alarm for all faces. Recalculate local midnight after DST and zone changes.
    private static void scheduleDate(Context c) {
        AlarmManager alarms = c.getSystemService(AlarmManager.class);
        PendingIntent tick = PendingIntent.getBroadcast(c,0,new Intent(c,PixelClockWidget.class).setAction(MIDNIGHT),
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        int[] ids = AppWidgetManager.getInstance(c).getAppWidgetIds(new ComponentName(c,PixelClockWidget.class));
        if (ids.length == 0) alarms.cancel(tick);
        else alarms.set(AlarmManager.RTC,ClockStyle.nextMidnight(ZonedDateTime.now()),tick);
    }
    @Override public void onUpdate(Context c,AppWidgetManager m,int[] ids){
        for(int id:ids)render(c,id);
        if (getClass() == PixelClockWidget.class) scheduleDate(c);
    }
    @Override public void onDisabled(Context c){if (getClass() == PixelClockWidget.class) scheduleDate(c);}
    @Override public void onAppWidgetOptionsChanged(Context c,AppWidgetManager m,int id,Bundle options){render(c,id);}
    @Override public void onReceive(Context c,Intent intent){
        super.onReceive(c,intent);
        String action = intent.getAction();
        if (Intent.ACTION_CONFIGURATION_CHANGED.equals(action) || Intent.ACTION_MY_PACKAGE_REPLACED.equals(action)
                || Intent.ACTION_WALLPAPER_CHANGED.equals(action) || Intent.ACTION_BOOT_COMPLETED.equals(action)
                || Intent.ACTION_TIME_CHANGED.equals(action) || Intent.ACTION_TIMEZONE_CHANGED.equals(action)
                || Intent.ACTION_LOCALE_CHANGED.equals(action) || MIDNIGHT.equals(action)) {
            AppWidgetManager m = AppWidgetManager.getInstance(c);
            onUpdate(c,m,m.getAppWidgetIds(new ComponentName(c,getClass())));
        }
    }
    @Override public void onDeleted(Context c,int[] ids){for(int id:ids){android.content.SharedPreferences.Editor e=prefs(c).edit();for(String suffix:new String[]{"round","panel","shape","style"})e.remove(id+suffix);e.apply();}}
}
