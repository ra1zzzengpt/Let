package local.monochrome.widget;
import android.content.*;
import org.json.*;
import java.net.*;
import java.io.*;
import java.util.*;

final class WeatherData {
    static final Object LOCK=new Object();
    static class City {
        final String name,label;final double lat,lon;
        City(JSONObject o) throws JSONException {
            name=o.getString("name");lat=o.getDouble("latitude");lon=o.getDouble("longitude");
            if(!WeatherModel.coordinates(lat,lon)||name.trim().isEmpty())throw new JSONException("Invalid city");
            String region=o.optString("admin1","");String country=o.optString("country","");
            label=name+(region.isEmpty()?"":", "+region)+(country.isEmpty()?"":", "+country);
        }
        String key(){return Double.toString(lat)+","+Double.toString(lon);}
        JSONObject json() {JSONObject o=new JSONObject();try{o.put("name",name);o.put("latitude",lat);o.put("longitude",lon);o.put("admin1",label.equals(name)?"":label.substring(name.length()+2));}catch(JSONException ignored){}return o;}
    }
    static SharedPreferences prefs(Context c){return c.getSharedPreferences("weather",0);}
    static String shape(Context c,int id){return prefs(c).getString(id+"shape",prefs(c).getBoolean(id+"pill",false)?"Capsule":"Rounded");}
    static String config(Context c,int id){return prefs(c).getString(id+"cities","[]");}
    static List<City> cities(String json) {
        List<City> cities=new ArrayList<>();try{JSONArray a=new JSONArray(json);for(int i=0;i<Math.min(2,a.length());i++)cities.add(new City(a.getJSONObject(i)));}catch(JSONException ignored){cities.clear();}return cities;
    }
    static List<City> cities(Context c,int id){return cities(config(c,id));}
    static String encode(List<City> cities){JSONArray a=new JSONArray();for(City city:cities)a.put(city.json());return a.toString();}
    static String key(int id,City city){return id+"cache:"+city.key();}
    static JSONObject cache(Context c,int id,City city) {try{return new JSONObject(prefs(c).getString(key(id,city),"{}"));}catch(JSONException e){return new JSONObject();}}
    static void save(Context c,int id,List<City> cities,String shape) {
        synchronized(LOCK) {
            SharedPreferences.Editor edit=prefs(c).edit();
            Set<String> retained=new HashSet<>();for(City city:cities)retained.add(key(id,city));
            for(String key:prefs(c).getAll().keySet())if(key.startsWith(id+"cache:")&&!retained.contains(key))edit.remove(key);
            edit.putString(id+"cities",encode(cities)).putString(id+"shape",shape).putInt(id+"page",0).apply();
        }
    }
    static void clear(Context c,int id){synchronized(LOCK){SharedPreferences.Editor e=prefs(c).edit();for(String key:prefs(c).getAll().keySet())if(key.startsWith(id+"cache:")||key.equals(id+"cities")||key.equals(id+"pill")||key.equals(id+"classic")||key.equals(id+"shape")||key.equals(id+"page"))e.remove(key);e.apply();}}
    static JSONObject get(String address) throws Exception {
        if(Thread.currentThread().isInterrupted())throw new InterruptedException();
        HttpURLConnection conn=(HttpURLConnection)new URL(address).openConnection();
        conn.setConnectTimeout(12000);conn.setReadTimeout(12000);conn.setInstanceFollowRedirects(false);
        conn.setRequestProperty("User-Agent","LetWidgets/5.0");
        try {
            if(conn.getResponseCode()!=200)throw new IOException("Weather service unavailable");
            try(InputStream in=conn.getInputStream();ByteArrayOutputStream out=new ByteArrayOutputStream()) {
                byte[] b=new byte[4096];int n;while((n=in.read(b))!=-1){if(Thread.currentThread().isInterrupted())throw new InterruptedException();out.write(b,0,n);if(out.size()>1024*1024)throw new IOException("Response too large");}
                return new JSONObject(new String(out.toByteArray(),java.nio.charset.StandardCharsets.UTF_8));
            }
        } finally {conn.disconnect();}
    }
    static List<City> search(String query) throws Exception {
        JSONObject response=get("https://geocoding-api.open-meteo.com/v1/search?count=10&language=en&name="+URLEncoder.encode(query,"UTF-8"));
        List<City> cities=new ArrayList<>();JSONArray a=response.optJSONArray("results");
        if(a!=null)for(int i=0;i<a.length();i++)cities.add(new City(a.getJSONObject(i)));return cities;
    }
    static JSONObject fetch(City city) throws Exception {
        JSONObject response=get("https://api.open-meteo.com/v1/forecast?latitude="+city.lat+"&longitude="+city.lon+"&current=temperature_2m,apparent_temperature,weather_code,is_day&daily=temperature_2m_max,temperature_2m_min,weather_code,precipitation_probability_max&hourly=temperature_2m,weather_code,is_day&forecast_days=7&timezone=auto");
        JSONObject current=response.getJSONObject("current"), daily=response.getJSONObject("daily");
        double temp=current.getDouble("temperature_2m");if(!Double.isFinite(temp))throw new IOException("No temperature");
        JSONObject result=new JSONObject();result.put("temp",temp);result.put("feels",current.getDouble("apparent_temperature"));result.put("code",current.getInt("weather_code"));result.put("day",current.getInt("is_day")==1);
        result.put("high",daily.getJSONArray("temperature_2m_max").getDouble(0));result.put("low",daily.getJSONArray("temperature_2m_min").getDouble(0));
        result.put("hours",hourly(response));result.put("days",weekly(daily));result.put("fetched",System.currentTimeMillis());return result;
    }
    static JSONArray weekly(JSONObject daily) throws JSONException {
        JSONArray days=new JSONArray();
        for(int i=0;i<Math.min(7,daily.getJSONArray("time").length());i++){
            double high=daily.getJSONArray("temperature_2m_max").optDouble(i,Double.NaN);
            double low=daily.getJSONArray("temperature_2m_min").optDouble(i,Double.NaN);
            if(!Double.isFinite(high)||!Double.isFinite(low))continue;
            JSONObject item=new JSONObject().put("date",daily.getJSONArray("time").getString(i))
                .put("high",high).put("low",low).put("code",daily.getJSONArray("weather_code").optInt(i,-1));
            JSONArray rain=daily.optJSONArray("precipitation_probability_max");
            if(rain!=null && !rain.isNull(i))item.put("rain",rain.getInt(i));
            days.put(item);
        }
        return days;
    }
    /** Next eight hourly points, aligned to the city's local clock. */
    static JSONArray hourly(JSONObject response) {
        JSONArray result=new JSONArray();JSONObject hourly=response.optJSONObject("hourly");
        if(hourly==null)return result;
        JSONArray times=hourly.optJSONArray("time"),temps=hourly.optJSONArray("temperature_2m"),codes=hourly.optJSONArray("weather_code"),days=hourly.optJSONArray("is_day");
        if(times==null||temps==null)return result;
        int start=0,localHour=-1,offset=response.optInt("utc_offset_seconds",Integer.MIN_VALUE);
        if(offset!=Integer.MIN_VALUE){long sec=System.currentTimeMillis()/1000+offset;localHour=(int)(((sec%86400)+86400)%86400/3600);}
        if(localHour>=0)for(int i=0;i<times.length();i++)if(hourOf(times.optString(i))==localHour){start=i;break;}
        for(int i=start,n=0;i<times.length()&&n<8;i++,n++) {
            double value=temps.optDouble(i,Double.NaN);if(Double.isNaN(value))continue;
            try{JSONObject item=new JSONObject();item.put("h",hourOf(times.optString(i)));item.put("temp",value);item.put("code",codes==null?0:codes.optInt(i,0));item.put("day",days==null||days.optInt(i,1)==1);result.put(item);}catch(JSONException ignored){}
        }
        return result;
    }
    static int hourOf(String time) {
        int at=time==null? -1:time.indexOf('T');
        if(at<0||at+3>time.length())return 0;
        try{return Integer.parseInt(time.substring(at+1,at+3));}catch(NumberFormatException e){return 0;}
    }
    static JSONArray hours(JSONObject data) {JSONArray hours=data.optJSONArray("hours");return hours==null?new JSONArray():hours;}
    static void refresh(Context c) {
        Map<String,JSONObject> fresh=new HashMap<>();
        for(int id:WeatherWidget.ids(c)) {
            String config=config(c,id);
            for(City city:cities(config)) {
                if(Thread.currentThread().isInterrupted())return;
                JSONObject result=fresh.get(city.key());
                try{
                    if(result==null){result=fetch(city);fresh.put(city.key(),result);}
                }catch(InterruptedException e){Thread.currentThread().interrupt();return;}
                catch(Exception e){
                    result=cache(c,id,city);
                    try{result.put("error",true);}catch(JSONException ignored){}
                }
                if(Thread.currentThread().isInterrupted())return;
                synchronized(LOCK){if(config.equals(config(c,id)) && WeatherWidget.owns(c,id))prefs(c).edit().putString(key(id,city),result.toString()).apply();}
            }
            WeatherWidget.render(c,id);
        }
    }
}
