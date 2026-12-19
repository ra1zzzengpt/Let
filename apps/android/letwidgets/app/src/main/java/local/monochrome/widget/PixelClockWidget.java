package local.monochrome.widget;
import android.app.PendingIntent;
import android.appwidget.*;
import android.content.*;
import android.graphics.*;
import android.os.Bundle;
import android.util.TypedValue;
import android.widget.RemoteViews;
/** Native clock views tick inside the launcher, including after this app's process exits. */
public class PixelClockWidget extends AppWidgetProvider {
    static android.content.SharedPreferences prefs(Context c){return c.getSharedPreferences("clocks",0);}
    static boolean owns(Context c,int id){AppWidgetProviderInfo i=AppWidgetManager.getInstance(c).getAppWidgetInfo(id);return i!=null&&(i.provider.equals(new ComponentName(c,PixelClockWidget.class))||i.provider.equals(new ComponentName(c,IosClockWidget.class)));}
    static boolean digital(Context c,int id){AppWidgetProviderInfo i=AppWidgetManager.getInstance(c).getAppWidgetInfo(id);return i!=null&&i.provider.equals(new ComponentName(c,IosClockWidget.class));}
    static String shape(Context c,int id){return prefs(c).getString(id+"shape",digital(c,id)?"Rounded":prefs(c).getBoolean(id+"round",false)?"Circle":"Circle");}
    static String style(Context c,int id){return prefs(c).getString(id+"style","Minimal");}
    static RemoteViews views(Context c,int id,int w,int h) {
        boolean digital=digital(c,id);String shape=shape(c,id),style=style(c,id);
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
            v=new RemoteViews(c.getPackageName(),"Outline".equals(style)?R.layout.analog_outline:R.layout.analog_bloom);
            v.setImageViewBitmap(R.id.clock_surface,ClockFace.dial(shape,style,384));
        }
        v.setOnClickPendingIntent(R.id.clock_root,PendingIntent.getActivity(c,0,new Intent(c,AlarmActivity.class),PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE));return v;
    }
    static void render(Context c,int id){if(owns(c,id))WidgetSizes.update(c,id,(w,h)->views(c,id,w,h));}
    static void refresh(Context c){for(Class<?> cls:new Class<?>[]{PixelClockWidget.class,IosClockWidget.class})for(int id:AppWidgetManager.getInstance(c).getAppWidgetIds(new ComponentName(c,cls)))render(c,id);}
    @Override public void onUpdate(Context c,AppWidgetManager m,int[] ids){for(int id:ids)render(c,id);}
    @Override public void onAppWidgetOptionsChanged(Context c,AppWidgetManager m,int id,Bundle options){render(c,id);}
    @Override public void onReceive(Context c,Intent intent){super.onReceive(c,intent);if(Intent.ACTION_CONFIGURATION_CHANGED.equals(intent.getAction())||Intent.ACTION_MY_PACKAGE_REPLACED.equals(intent.getAction()))refresh(c);}
    @Override public void onDeleted(Context c,int[] ids){for(int id:ids){android.content.SharedPreferences.Editor e=prefs(c).edit();for(String suffix:new String[]{"round","panel","shape","style"})e.remove(id+suffix);e.apply();}}
}
