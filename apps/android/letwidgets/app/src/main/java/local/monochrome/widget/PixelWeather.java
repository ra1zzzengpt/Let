package local.monochrome.widget;

import android.app.PendingIntent;
import android.content.*;
import android.graphics.*;
import android.content.res.Configuration;
import android.graphics.drawable.Icon;
import android.os.Build;
import android.text.TextPaint;
import android.text.TextUtils;
import android.widget.RemoteViews;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.*;
import org.json.*;

/** Static weather art sized in launcher dp. All hit targets remain native RemoteViews. */
final class PixelWeather {
    private final Context context;
    private final Canvas canvas;
    private final Bitmap image;
    private final int face,ink,mint,ice;
    private final TextPaint paint=new TextPaint(Paint.ANTI_ALIAS_FLAG|Paint.FILTER_BITMAP_FLAG);
    private final float w,h;
    private final boolean clock24;
    private PixelWeather(Context c,int width,int height){
        context=c;w=width;h=height;clock24=android.text.format.DateFormat.is24HourFormat(c);
        face=c.getColor(R.color.clock_face);ink=c.getColor(R.color.clock_date);
        mint=c.getColor(R.color.clock_minute);ice=c.getColor(R.color.clock_second);
        // Bound memory even when a foldable launcher supplies several size alternatives.
        float scale=Math.min(c.getResources().getDisplayMetrics().density,(float)Math.sqrt(180000f/(w*h)));
        image=Bitmap.createBitmap(Math.round(w*scale),Math.round(h*scale),Bitmap.Config.ARGB_8888);
        canvas=new Canvas(image);canvas.scale(image.getWidth()/w,image.getHeight()/h);
    }
    static RemoteViews views(Context c,int id,int w,int h,Class<?> kind){
        List<WeatherData.City> cities=WeatherData.cities(c,id);
        WeatherData.City city=cities.isEmpty()?null:cities.get(WeatherWidget.page(c,id,cities.size()));
        JSONObject data=city==null?new JSONObject():WeatherData.cache(c,id,city);
        String label=city==null?"Choose a city":city.name;
        String temp=temperature(data,"temp");
        String caption=city==null?label:label+", "+temp+" Celsius, "+WeatherWidget.detail(data)+", "+WeatherWidget.status(data);
        PendingIntent open=WeatherWidget.activity(c,id,city==null?WeatherSettingsActivity.class:WeatherActivity.class);
        if(kind==GlanceWidget.class){
            RemoteViews v=new RemoteViews(c.getPackageName(),R.layout.glance);
            DigitalWidget.date(v,R.id.glance_date);
            Intent date=Intent.makeMainSelectorActivity(Intent.ACTION_MAIN,Intent.CATEGORY_APP_CALENDAR);
            v.setOnClickPendingIntent(R.id.glance_date,PendingIntent.getActivity(c,id,date,PendingIntent.FLAG_IMMUTABLE));
            v.setOnClickPendingIntent(R.id.weather_open,open);
            v.setImageViewBitmap(R.id.weather_icon,WeatherArt.icon(c,data.optInt("code",-1),data.optBoolean("day",true)));
            String line=city==null?label:data.has("temp")?temp+"   ·   "+label:WeatherWidget.shortStatus(data,false);
            if(data.has("temp")&&stale(data))line+="  ·  Cached";
            v.setTextViewText(R.id.weather_temp,line);v.setContentDescription(R.id.weather_open,caption);
            return v;
        }
        boolean capsule=kind==ConditionsWidget.class;
        RemoteViews v=new RemoteViews(c.getPackageName(),capsule?R.layout.conditions:R.layout.forecast);
        if(Build.VERSION.SDK_INT>=31){
            // Launcher re-inflation after a night-mode switch must not wait for a network job.
            v.setIcon(R.id.weather_surface,"setImageIcon",
                palette(c,Configuration.UI_MODE_NIGHT_NO,w,h,label,data,capsule),
                palette(c,Configuration.UI_MODE_NIGHT_YES,w,h,label,data,capsule));
        }else v.setImageViewBitmap(R.id.weather_surface,draw(c,w,h,label,data,capsule));
        v.setOnClickPendingIntent(R.id.weather_open,open);v.setContentDescription(R.id.weather_open,caption);
        v.setOnClickPendingIntent(R.id.weather_previous,cities.size()>1?WeatherWidget.action(c,id,WeatherWidget.PREVIOUS):open);
        v.setOnClickPendingIntent(R.id.weather_next,cities.size()>1?WeatherWidget.action(c,id,WeatherWidget.NEXT):open);
        if(cities.size()<2){v.setContentDescription(R.id.weather_previous,caption);v.setContentDescription(R.id.weather_next,caption);}
        return v;
    }
    private static Icon palette(Context c,int mode,int w,int h,String label,JSONObject data,boolean capsule){
        Configuration config=new Configuration(c.getResources().getConfiguration());
        config.uiMode=(config.uiMode&~Configuration.UI_MODE_NIGHT_MASK)|mode;
        return Icon.createWithBitmap(draw(c.createConfigurationContext(config),w,h,label,data,capsule));
    }
    /** Gallery only. Widget instances never use synthetic readings. */
    static JSONObject sample(){
        try{
            JSONArray hours=new JSONArray(),days=new JSONArray();
            int[] codes={2,2,3,61,1,0,3};
            for(int i=0;i<codes.length;i++){
                hours.put(new JSONObject().put("h",10+i).put("code",codes[i]).put("temp",18+i%4));
                days.put(new JSONObject().put("date",LocalDate.now().plusDays(i).toString()).put("code",codes[i])
                    .put("high",21+i%3).put("low",13+i%4));
            }
            return new JSONObject().put("hours",hours).put("days",days).put("temp",18).put("high",21).put("low",13)
                .put("code",2).put("day",true).put("fetched",System.currentTimeMillis());
        }catch(JSONException impossible){throw new AssertionError(impossible);}
    }
    private static boolean stale(JSONObject d){return d.optBoolean("error")||WeatherModel.stale(d.optLong("fetched"),System.currentTimeMillis());}
    private static String temperature(JSONObject d,String key){return WeatherModel.temperature(d.optDouble(key,Double.NaN));}
    static String weekday(JSONObject d){
        try{return LocalDate.parse(d.optString("date")).format(DateTimeFormatter.ofPattern("EEE",Locale.getDefault()));}
        catch(java.time.DateTimeException e){return "—";}
    }
    static Bitmap draw(Context c,int w,int h,String label,JSONObject data,boolean capsule){
        PixelWeather art=new PixelWeather(c,w,h);
        if(capsule||w<110)art.capsule(data,label);else art.forecast(data,label);
        return art.image;
    }
    private void text(String str,float x,float y,float size,float width,int color,Paint.Align align){
        paint.setColor(color);paint.setTextSize(size);paint.setTextAlign(align);
        paint.setTypeface(Typeface.create(size<20?"sans-serif-medium":"sans-serif",Typeface.NORMAL));
        if(paint.measureText(str)>width)paint.setTextSize(Math.max(size*.70f,width*size/paint.measureText(str)));
        String value=TextUtils.ellipsize(str,paint,width,TextUtils.TruncateAt.END).toString();
        canvas.drawText(value,x,y-(paint.ascent()+paint.descent())/2,paint);
    }
    private void icon(JSONObject d,float x,float y,float size){
        Bitmap b=WeatherArt.icon(context,d.optInt("code",-1),d.optBoolean("day",true));
        canvas.drawBitmap(b,null,new RectF(x-size/2,y-size/2,x+size/2,y+size/2),paint);
    }
    private void capsule(JSONObject d,String label){
        float small=Math.min(w,h),r=Math.min(small*.49f,Math.max(w,h)*.295f);
        boolean single=Math.max(w,h)<86;
        if(single)r=small*.49f;
        float x=single?w/2:r,y=single?h/2:h-r;
        paint.setColor(face);paint.setStrokeWidth(2*r);paint.setStrokeCap(Paint.Cap.ROUND);
        canvas.drawLine(x,y,w-x,h-y,paint);canvas.drawCircle(x,y,r,paint);
        if(!single)icon(d,w-x,h-y,1.56f*r);
        String value=d.has("temp")?(stale(d)?"≈":"")+temperature(d,"temp"):d.optBoolean("error")?"Retry":"+";
        text(value,x,y,r*.93f,1.68f*r,mint,Paint.Align.CENTER);
        if(h>2.55f*w)text(label,w/2,h/2,r*.34f,w*.86f,ink,Paint.Align.CENTER);
    }
    private void forecast(JSONObject d,String label){
        float radius=Math.min(32,h*.42f);paint.setColor(face);canvas.drawRoundRect(0,0,w,h,radius,radius,paint);
        float pad=Math.min(w*.085f,18);
        JSONArray hours=d.optJSONArray("hours"),days=d.optJSONArray("days");
        boolean hourRow=h>=146 && w>=150 && hours!=null && hours.length()>0;
        boolean dayRow=hourRow && h>=224 && w>=205 && days!=null && days.length()>0;
        float rowHeight=Math.min(96,h*(dayRow?.29f:.39f));
        float top=h-(hourRow?rowHeight:0)-(dayRow?rowHeight:0);
        boolean compact=top<82;
        float t=compact?top*.64f:top*.52f;
        float iconSize=Math.min(w*.27f,top*.60f);
        if(!d.has("temp")){
            text(label,pad,h*.37f,18,w-pad*2,ink,Paint.Align.LEFT);
            text(label.equals("Choose a city")?"Tap to set up":WeatherWidget.shortStatus(d,false),pad,h*.68f,14,w-pad*2,mint,Paint.Align.LEFT);return;
        }
        text(label,pad,top*.19f,Math.min(17,top*.23f),w*(w>=192?.55f:.83f),ink,Paint.Align.LEFT);
        if(w>=192)text(WeatherWidget.shortStatus(d,false),w-pad,top*.19f,Math.min(13,top*.19f),w*.32f,ice,Paint.Align.RIGHT);
        text((w<192&&stale(d)?"≈":"")+temperature(d,"temp"),pad,t,Math.min(top*.52f,74),w*.49f,mint,Paint.Align.LEFT);
        icon(d,w-pad-iconSize*.48f,t,iconSize);
        if(!compact){
            String range="↑ "+temperature(d,"high")+"   ↓ "+temperature(d,"low");
            if(w>=232)text(WeatherModel.condition(d.optInt("code",-1),d.optBoolean("day",true)),pad,top*.85f,14,w*.47f,ink,Paint.Align.LEFT);
            text(range,w>=232?w-pad:pad,top*.85f,14,w>=232?w*.39f:w-2*pad,ice,w>=232?Paint.Align.RIGHT:Paint.Align.LEFT);
        }
        if(hourRow)row(hours,top,rowHeight,false,stale(d));
        if(dayRow)row(days,top+rowHeight,rowHeight,true,false);
    }
    private void row(JSONArray items,float y,float height,boolean daily,boolean cached){
        int count=WeatherModel.forecastCount(w,items.length(),daily);
        float cell=(w-18)/count;
        paint.setColor(context.getColor(R.color.clock_mark));paint.setAlpha(80);
        canvas.drawRoundRect(9,y,w-9,y+height-9,20,20,paint);paint.setAlpha(255);
        for(int i=0;i<count;i++){
            JSONObject item=items.optJSONObject(i);if(item==null)continue;
            String time=WeatherModel.hourLabel(item.optInt("h"),clock24);
            float x=9+cell*(i+.5f),span=height-9;
            text(daily?weekday(item):i==0&&!cached?"Now":time,x,y+span*.19f,Math.min(13,span*.22f),cell*.92f,ink,Paint.Align.CENTER);
            icon(item,x,y+span*.49f,Math.min(cell*.74f,span*.44f));
            String value=daily?temperature(item,"high")+"/"+temperature(item,"low"):temperature(item,"temp");
            text(value,x,y+span*.81f,Math.min(daily?12:15,span*.25f),cell*.95f,mint,Paint.Align.CENTER);
        }
    }
}
