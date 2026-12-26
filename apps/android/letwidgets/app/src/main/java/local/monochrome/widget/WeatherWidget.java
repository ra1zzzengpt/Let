package local.monochrome.widget;
import android.app.PendingIntent;
import android.appwidget.*;
import android.content.*;
import android.graphics.Bitmap;
import android.os.Bundle;
import android.view.View;
import android.widget.RemoteViews;
import java.util.*;
import org.json.JSONObject;
public class WeatherWidget extends AppWidgetProvider {
    static final String PREVIOUS="local.monochrome.weather.PREVIOUS",NEXT="local.monochrome.weather.NEXT",REFRESH="local.monochrome.weather.REFRESH";
    private static final Class<?>[] PROVIDERS={WeatherWidget.class,ConditionsWidget.class,GlanceWidget.class};
    static int[] ids(Context c){
        AppWidgetManager manager=AppWidgetManager.getInstance(c);
        return Arrays.stream(PROVIDERS).flatMapToInt(cls->Arrays.stream(manager.getAppWidgetIds(new ComponentName(c,cls)))).toArray();
    }
    static Class<?> type(Context c,int id){
        AppWidgetProviderInfo info=AppWidgetManager.getInstance(c).getAppWidgetInfo(id);
        if(info!=null)for(Class<?> cls:PROVIDERS)if(info.provider.equals(new ComponentName(c,cls)))return cls;
        return null;
    }
    static boolean owns(Context c,int id){return type(c,id)!=null;}
    static int page(Context c,int id,int count){return count==0?0:Math.floorMod(WeatherData.prefs(c).getInt(id+"page",0),count);}
    static PendingIntent activity(Context c,int id,Class<?> cls){return PendingIntent.getActivity(c,id,new Intent(c,cls).setData(android.net.Uri.parse("devwidgets://weather/"+id)).putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,id),PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);}
    static PendingIntent action(Context c,int id,String action){return PendingIntent.getBroadcast(c,id,new Intent(c,WeatherWidget.class).setAction(action).putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,id),PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);}
    static String status(JSONObject data) {
        long fetched=data.optLong("fetched",0);if(fetched==0)return data.optBoolean("error")?"Unavailable · open to retry":"Waiting for weather…";
        String time=android.text.format.DateFormat.format("MM/dd HH:mm",fetched).toString();
        return (data.optBoolean("error")||WeatherModel.stale(fetched,System.currentTimeMillis())?"Cached · ":"As of ")+time;
    }
    static String shortStatus(JSONObject data,boolean narrow) {
        long fetched=data.optLong("fetched",0);
        if(fetched==0)return data.optBoolean("error")?"No data":"Loading…";
        String time=android.text.format.DateFormat.format("HH:mm",fetched).toString();
        boolean cached=data.optBoolean("error")||WeatherModel.stale(fetched,System.currentTimeMillis());
        return cached?(narrow?"Cached\n":"≈ ")+time:time;
    }
    static String extremes(JSONObject data){return data.has("temp")?"↑ "+WeatherModel.temperature(data.optDouble("high",Double.NaN))+"\n↓ "+WeatherModel.temperature(data.optDouble("low",Double.NaN)):"";}
    static String detail(JSONObject data){
        if(!data.has("temp"))return "Choose cities · Open-Meteo";
        return WeatherModel.condition(data.optInt("code",-1),data.optBoolean("day",true))
            +"\n↑ "+WeatherModel.temperature(data.optDouble("high",Double.NaN))+"   ↓ "+WeatherModel.temperature(data.optDouble("low",Double.NaN));
    }
    static RemoteViews views(Context c,int id,int w,int h,Class<?> provider) {
        if(provider!=WeatherWidget.class || !WeatherData.prefs(c).getBoolean(id+"classic",false))
            return PixelWeather.views(c,id,w,h,provider);

        List<WeatherData.City> cities=WeatherData.cities(c,id);int page=page(c,id,cities.size());
        String shape=WeatherData.shape(c,id);int[] inset=WeatherLayout.insets(shape,w,h);
        int contentHeight=h-inset[1]*2;boolean narrow=WeatherLayout.narrow(w,h);boolean compact=!narrow&&contentHeight<90;boolean card=!narrow&&!compact;
        RemoteViews v=new RemoteViews(c.getPackageName(),narrow?R.layout.weather_narrow:compact?R.layout.weather_compact:R.layout.weather_widget);
        float d=c.getResources().getDisplayMetrics().density;
        v.setImageViewBitmap(R.id.weather_surface,WidgetAppearance.remoteSurface("Circle".equals(shape)?"Oval":shape,w,h));
        v.setViewPadding(R.id.weather_content,Math.round(inset[0]*d),Math.round(inset[1]*d),Math.round(inset[0]*d),Math.round(inset[1]*d));
        if(narrow) {
            v.setViewVisibility(R.id.weather_icon,WeatherLayout.icon(contentHeight)?View.VISIBLE:View.GONE);
            v.setViewVisibility(R.id.weather_detail,WeatherLayout.detail(contentHeight)?View.VISIBLE:View.GONE);
            v.setViewVisibility(R.id.weather_status,WeatherLayout.timestamp(contentHeight)?View.VISIBLE:View.GONE);
        }
        PendingIntent settings=activity(c,id,WeatherSettingsActivity.class),open=cities.isEmpty()?settings:activity(c,id,WeatherActivity.class);
        v.setOnClickPendingIntent(R.id.weather_open,open);
        v.setOnClickPendingIntent(R.id.weather_next,cities.size()>1?action(c,id,NEXT):open);
        v.setOnClickPendingIntent(R.id.weather_previous,cities.size()>1?action(c,id,PREVIOUS):open);
        v.setContentDescription(R.id.weather_next,cities.size()>1?"Next city":"Open weather");
        v.setContentDescription(R.id.weather_previous,cities.size()>1?"Previous city":"Open weather");
        if(card)v.setViewVisibility(R.id.weather_strip,View.GONE);
        if(cities.isEmpty()){v.setTextViewText(R.id.weather_status,"Set up");v.setTextViewText(R.id.weather_detail,"Choose a city · Open-Meteo");v.setImageViewBitmap(R.id.weather_icon,WeatherArt.icon(c,-1,true));return v;}
        WeatherData.City city=cities.get(page);JSONObject data=WeatherData.cache(c,id,city);
        String temp=WeatherModel.temperature(data.optDouble("temp",Double.NaN));
        v.setTextViewText(R.id.weather_city,city.name);v.setTextViewText(R.id.weather_temp,temp);v.setTextViewText(R.id.weather_detail,narrow?extremes(data):detail(data));v.setTextViewText(R.id.weather_status,shortStatus(data,narrow));
        v.setImageViewBitmap(R.id.weather_icon,WeatherArt.icon(c,data.optInt("code",-1),data.optBoolean("day",true)));
        if(card) {
            org.json.JSONArray hours=WeatherData.hours(data);
            if(WeatherLayout.strip(contentHeight)&&hours.length()>0) {
                int stripWidth=Math.max(1,Math.round((w-2*inset[0])*d)),stripHeight=Math.max(1,Math.round(38*d));
                if(stripWidth>1024) {float k=1024f/stripWidth;stripWidth=1024;stripHeight=Math.max(1,Math.round(stripHeight*k));}
                Bitmap strip=WeatherArt.strip(c,hours,stripWidth,stripHeight);
                if(strip!=null){v.setImageViewBitmap(R.id.weather_strip,strip);v.setViewVisibility(R.id.weather_strip,View.VISIBLE);}
            }
        }
        v.setContentDescription(R.id.weather_open,city.label+", "+temp+" Celsius, "+detail(data)+", "+status(data)+". Open weather.");
        v.setContentDescription(R.id.weather_city,city.label);
        return v;
    }
    static void render(Context c,int id){Class<?> cls=type(c,id);if(cls!=null)WidgetSizes.update(c,id,(w,h)->views(c,id,w,h,cls));}
    @Override public void onUpdate(Context c,AppWidgetManager m,int[] ids){for(int id:ids)render(c,id);WeatherJob.schedule(c);WeatherJob.request(c);}
    @Override public void onAppWidgetOptionsChanged(Context c,AppWidgetManager m,int id,Bundle options){render(c,id);}
    @Override public void onDeleted(Context c,int[] ids){for(int id:ids)WeatherData.clear(c,id);}
    @Override public void onDisabled(Context c){WeatherJob.schedule(c);}
    @Override public void onReceive(Context c,Intent intent) {
        super.onReceive(c,intent);String action=intent.getAction();int id=intent.getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,-1);
        if((NEXT.equals(action)||PREVIOUS.equals(action))&&owns(c,id)){List<WeatherData.City> cities=WeatherData.cities(c,id);WeatherData.prefs(c).edit().putInt(id+"page",WeatherModel.move(page(c,id,cities.size()),PREVIOUS.equals(action)?-1:1,cities.size())).apply();render(c,id);}
        else if(REFRESH.equals(action)&&owns(c,id))WeatherJob.request(c);
        else if(getClass()==WeatherWidget.class && (Intent.ACTION_BOOT_COMPLETED.equals(action)||Intent.ACTION_MY_PACKAGE_REPLACED.equals(action))){WeatherJob.schedule(c);for(int widget:ids(c))render(c,widget);}
    }
}
