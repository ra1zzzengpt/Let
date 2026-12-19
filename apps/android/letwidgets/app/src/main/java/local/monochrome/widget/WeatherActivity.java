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
    private int id;private TextView city,temp,details,status;private ImageView icon;private Button next;private float downX,downY;
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);id=getIntent().getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,-1);if(!WeatherWidget.owns(this,id)){finish();return;}
        LinearLayout outer=PhotoUi.root(this);ScrollView scroll=new ScrollView(this);outer.addView(scroll,new LinearLayout.LayoutParams(-1,-1));LinearLayout root=new LinearLayout(this);root.setOrientation(1);scroll.addView(root);
        PhotoUi.text(this,root,"Weather",28);
        LinearLayout card=new LinearLayout(this);card.setOrientation(1);card.setPadding(24,16,24,16);card.setBackgroundResource(R.drawable.pixel_bg);root.addView(card);
        city=PhotoUi.text(this,card,"",22);temp=PhotoUi.text(this,card,"",76);icon=new ImageView(this);card.addView(icon,new LinearLayout.LayoutParams(-1,PhotoUi.dp(this,96)));details=PhotoUi.text(this,card,"",18);status=PhotoUi.text(this,card,"",14);
        for(TextView t:new TextView[]{city,temp,details,status})t.setTextColor(getColor(R.color.pixel_ink));
        card.setContentDescription("Weather card. Swipe left or right to switch cities.");
        card.setOnTouchListener((v,e)->{if(e.getActionMasked()==MotionEvent.ACTION_DOWN){downX=e.getX();downY=e.getY();return true;}if(e.getActionMasked()==MotionEvent.ACTION_UP){float dx=e.getX()-downX,dy=e.getY()-downY;if(Math.abs(dx)>PhotoUi.dp(this,48)&&Math.abs(dx)>Math.abs(dy)*1.5f)switchCity();else v.performClick();return true;}return true;});
        next=PhotoUi.button(this,root,"Next city",v->switchCity());
        PhotoUi.button(this,root,"Refresh",v->{boolean requested=WeatherJob.request(this);Toast.makeText(this,requested?"Refresh queued; waiting for network if offline.":"Please wait a few seconds before refreshing again.",Toast.LENGTH_SHORT).show();});
        PhotoUi.button(this,root,"Choose cities & appearance",v->startActivity(new Intent(this,WeatherSettingsActivity.class).putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,id)));
        PhotoUi.text(this,root,"Open-Meteo · °C\nCurrent conditions are weather model estimates. Updates are approximately every 30 minutes; Android may delay them to save battery. Cached values keep their update time.",13);
        PhotoUi.button(this,root,"Weather data · Open-Meteo",v->startActivity(new Intent(Intent.ACTION_VIEW,android.net.Uri.parse("https://open-meteo.com/"))));
    }
    private void switchCity(){List<WeatherData.City> cities=WeatherData.cities(this,id);WeatherData.prefs(this).edit().putInt(id+"page",WeatherModel.next(WeatherWidget.page(this,id,cities.size()),cities.size())).apply();WeatherWidget.render(this,id);render();}
    private void render(){if(city==null)return;List<WeatherData.City> cities=WeatherData.cities(this,id);if(cities.isEmpty()){city.setText("Choose a city");temp.setText("—°");details.setText("");status.setText("No city selected");next.setVisibility(View.GONE);return;}int page=WeatherWidget.page(this,id,cities.size());WeatherData.City selected=cities.get(page);JSONObject data=WeatherData.cache(this,id,selected);city.setText(selected.label);temp.setText(WeatherModel.temperature(data.optDouble("temp",Double.NaN)));details.setText(WeatherWidget.detail(data)+(data.has("feels")?"\nFeels like "+WeatherModel.temperature(data.optDouble("feels")):""));status.setText(WeatherWidget.status(data));icon.setImageBitmap(WeatherArt.icon(this,data.optInt("code",-1),data.optBoolean("day",true)));icon.setContentDescription(WeatherModel.condition(data.optInt("code",-1),data.optBoolean("day",true)));next.setVisibility(cities.size()>1?View.VISIBLE:View.GONE);next.setText("City "+(page+1)+" / "+cities.size()+" · Next ›");}
    @Override protected void onStart(){super.onStart();WeatherData.prefs(this).registerOnSharedPreferenceChangeListener(this);render();}
    @Override protected void onStop(){WeatherData.prefs(this).unregisterOnSharedPreferenceChangeListener(this);super.onStop();}
    @Override public void onSharedPreferenceChanged(SharedPreferences prefs,String key){if(key==null||key.startsWith(id+"cache:")||key.equals(id+"cities")||key.equals(id+"page"))render();}
}
