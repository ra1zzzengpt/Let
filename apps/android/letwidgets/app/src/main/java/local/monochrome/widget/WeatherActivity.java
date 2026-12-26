package local.monochrome.widget;
import android.app.Activity;
import android.appwidget.AppWidgetManager;
import android.content.*;
import android.os.Bundle;
import android.view.*;
import android.widget.*;
import java.util.List;
import org.json.JSONObject;
public class WeatherActivity extends Activity implements SharedPreferences.OnSharedPreferenceChangeListener {
    private LinearLayout outlook;private int id;private TextView city,temp,details,status;private ImageView icon;private Button next;private float downX,downY;
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);id=getIntent().getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,-1);if(!WeatherWidget.owns(this,id)){finish();return;}
        LinearLayout outer=PhotoUi.root(this);ScrollView scroll=new ScrollView(this);outer.addView(scroll,new LinearLayout.LayoutParams(-1,-1));LinearLayout root=new LinearLayout(this);root.setOrientation(1);scroll.addView(root);
        PhotoUi.text(this,root,"Weather",28);
        LinearLayout card=new LinearLayout(this);card.setOrientation(1);android.graphics.drawable.GradientDrawable background=new android.graphics.drawable.GradientDrawable();
        background.setColor(getColor(R.color.clock_face));background.setCornerRadius(PhotoUi.dp(this,32));card.setBackground(background);root.addView(card);
        city=PhotoUi.text(this,card,"",22);
        LinearLayout current=new LinearLayout(this);current.setGravity(Gravity.CENTER_VERTICAL);card.addView(current);
        temp=PhotoUi.text(this,current,"",76);temp.setLayoutParams(new LinearLayout.LayoutParams(0,-2,1));
        temp.setMaxLines(1);temp.setAutoSizeTextTypeUniformWithConfiguration(18,76,1,android.util.TypedValue.COMPLEX_UNIT_SP);
        icon=new ImageView(this);card.setPadding(PhotoUi.dp(this,20),PhotoUi.dp(this,8),PhotoUi.dp(this,20),PhotoUi.dp(this,8));
        current.addView(icon,new LinearLayout.LayoutParams(PhotoUi.dp(this,85),PhotoUi.dp(this,85)));
        details=PhotoUi.text(this,card,"",18);status=PhotoUi.text(this,card,"",14);
        for(TextView t:new TextView[]{city,temp,details,status})t.setTextColor(getColor(R.color.clock_date));
        temp.setTextColor(getColor(R.color.clock_minute));status.setTextColor(getColor(R.color.clock_second));
        card.setContentDescription("Weather card. Swipe left or right to switch cities.");
        card.setOnTouchListener((v,e)->{if(e.getActionMasked()==MotionEvent.ACTION_DOWN){downX=e.getX();downY=e.getY();return true;}if(e.getActionMasked()==MotionEvent.ACTION_UP){float dx=e.getX()-downX,dy=e.getY()-downY;if(Math.abs(dx)>PhotoUi.dp(this,48)&&Math.abs(dx)>Math.abs(dy)*1.5f)switchCity();else v.performClick();return true;}return true;});
        outlook=new LinearLayout(this);outlook.setOrientation(1);root.addView(outlook);
        next=PhotoUi.button(this,root,"Next city",v->switchCity());
        PhotoUi.button(this,root,"Refresh",v->{boolean requested=WeatherJob.request(this);Toast.makeText(this,requested?"Refresh queued; waiting for network if offline.":"Please wait a few seconds before refreshing again.",Toast.LENGTH_SHORT).show();});
        PhotoUi.button(this,root,"Choose cities & appearance",v->startActivity(new Intent(this,WeatherSettingsActivity.class).putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,id)));
        PhotoUi.text(this,root,"Open-Meteo · °C\nCurrent conditions are weather model estimates. Updates are approximately every 30 minutes; Android may delay them to save battery. Cached values keep their update time.",13);
        PhotoUi.button(this,root,"Weather data · Open-Meteo",v->startActivity(new Intent(Intent.ACTION_VIEW,android.net.Uri.parse("https://open-meteo.com/"))));
    }
    private void outlook(JSONObject data){
        outlook.removeAllViews();
        org.json.JSONArray hours=WeatherData.hours(data),days=data.optJSONArray("days");
        if(hours.length()>0){
            PhotoUi.text(this,outlook,"Hourly · local time",18);
            HorizontalScrollView strip=new HorizontalScrollView(this);outlook.addView(strip);
            LinearLayout columns=new LinearLayout(this);strip.addView(columns);
            for(int i=0;i<hours.length();i++){
                JSONObject item=hours.optJSONObject(i);if(item==null)continue;
                LinearLayout col=new LinearLayout(this);col.setOrientation(1);col.setGravity(Gravity.CENTER);
                columns.addView(col,new LinearLayout.LayoutParams(PhotoUi.dp(this,65),-2));
                PhotoUi.text(this,col,WeatherModel.hourLabel(item.optInt("h"),android.text.format.DateFormat.is24HourFormat(this)),14);
                weatherIcon(col,item);
                PhotoUi.text(this,col,WeatherModel.temperature(item.optDouble("temp")),17);
            }
        }
        if(days==null||days.length()==0)return;
        PhotoUi.text(this,outlook,"7 days · chance of precipitation",18);
        for(int i=0;i<days.length();i++){
            JSONObject item=days.optJSONObject(i);if(item==null)continue;
            LinearLayout row=new LinearLayout(this);row.setGravity(Gravity.CENTER_VERTICAL);outlook.addView(row);
            PhotoUi.text(this,row,PixelWeather.weekday(item),15).setLayoutParams(new LinearLayout.LayoutParams(0,-2,1));
            weatherIcon(row,item);
            PhotoUi.text(this,row,item.has("rain")?"  "+item.optInt("rain")+"%":"",14).setLayoutParams(new LinearLayout.LayoutParams(0,-2,1));
            PhotoUi.text(this,row,"↑ "+WeatherModel.temperature(item.optDouble("high"))+"   ↓ "+WeatherModel.temperature(item.optDouble("low")),16);
        }
    }
    private void weatherIcon(LinearLayout parent,JSONObject item){
        ImageView icon=new ImageView(this);int side=PhotoUi.dp(this,34);
        icon.setImageBitmap(WeatherArt.icon(this,item.optInt("code",-1),item.optBoolean("day",true)));
        icon.setContentDescription(WeatherModel.condition(item.optInt("code",-1),item.optBoolean("day",true)));
        parent.addView(icon,new LinearLayout.LayoutParams(side,side));
    }
    private void switchCity(){List<WeatherData.City> cities=WeatherData.cities(this,id);WeatherData.prefs(this).edit().putInt(id+"page",WeatherModel.next(WeatherWidget.page(this,id,cities.size()),cities.size())).apply();WeatherWidget.render(this,id);render();}
    private void render(){if(city==null)return;List<WeatherData.City> cities=WeatherData.cities(this,id);if(cities.isEmpty()){city.setText("Choose a city");temp.setText("—°");details.setText("");status.setText("No city selected");next.setVisibility(View.GONE);return;}int page=WeatherWidget.page(this,id,cities.size());WeatherData.City selected=cities.get(page);JSONObject data=WeatherData.cache(this,id,selected);city.setText(selected.label);temp.setText(WeatherModel.temperature(data.optDouble("temp",Double.NaN)));details.setText(WeatherWidget.detail(data)+(data.has("feels")?"\nFeels like "+WeatherModel.temperature(data.optDouble("feels")):""));status.setText(WeatherWidget.status(data));outlook(data);icon.setImageBitmap(WeatherArt.icon(this,data.optInt("code",-1),data.optBoolean("day",true)));icon.setContentDescription(WeatherModel.condition(data.optInt("code",-1),data.optBoolean("day",true)));next.setVisibility(cities.size()>1?View.VISIBLE:View.GONE);next.setText("City "+(page+1)+" / "+cities.size()+" · Next ›");}
    @Override protected void onStart(){super.onStart();WeatherData.prefs(this).registerOnSharedPreferenceChangeListener(this);render();}
    @Override protected void onStop(){WeatherData.prefs(this).unregisterOnSharedPreferenceChangeListener(this);super.onStop();}
    @Override public void onSharedPreferenceChanged(SharedPreferences prefs,String key){if(key==null||key.startsWith(id+"cache:")||key.equals(id+"cities")||key.equals(id+"page"))render();}
}
