package local.monochrome.widget;
import android.app.Activity;
import android.appwidget.AppWidgetManager;
import android.content.Intent;
import android.os.Bundle;
import android.widget.*;
import android.view.View;
import java.util.*;
import java.util.concurrent.*;

public class WeatherSettingsActivity extends Activity {
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private Future<?> search;private int generation,id;private final WeatherData.City[] chosen=new WeatherData.City[2];
    private final TextView[] labels=new TextView[2];private LinearLayout results;private TextView status;private EditText query;private CheckBox second,classic;private String shape;private RadioGroup slot;
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);setResult(RESULT_CANCELED);id=getIntent().getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,-1);
        if(!WeatherWidget.owns(this,id)){finish();return;}
        List<WeatherData.City> existing=WeatherData.cities(state==null?WeatherData.config(this,id):state.getString("cities","[]"));
        for(int i=0;i<existing.size();i++)chosen[i]=existing.get(i);
        LinearLayout outer=PhotoUi.root(this);ScrollView scroll=new ScrollView(this);outer.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));LinearLayout root=new LinearLayout(this);root.setOrientation(1);scroll.addView(root);
        PhotoUi.text(this,root,"Weather · your cities",26);
        PhotoUi.text(this,root,"Choose one city or two. Open the weather card or LetWidgets to return here. Temperatures are in °C.",15);
        second=new CheckBox(this);second.setText("Two cities");second.setChecked(state==null?existing.size()>1:state.getBoolean("second"));root.addView(second);
        for(int i=0;i<2;i++)labels[i]=PhotoUi.text(this,root,"",15);updateLabels();
        slot=new RadioGroup(this);slot.setOrientation(0);for(int i=0;i<2;i++){RadioButton b=new RadioButton(this);b.setId(100+i);b.setText("City "+(i+1));slot.addView(b);}slot.check(100);root.addView(slot);slot.getChildAt(1).setEnabled(second.isChecked());
        second.setOnCheckedChangeListener((b,on)->{slot.getChildAt(1).setEnabled(on);if(!on)slot.check(100);updateLabels();});
        query=new EditText(this);query.setHint("Search city, e.g. Moscow");query.setSingleLine(true);query.setInputType(android.text.InputType.TYPE_CLASS_TEXT);root.addView(query);
        PhotoUi.button(this,root,"Search cities",v->search());status=PhotoUi.text(this,root,"",13);results=new LinearLayout(this);results.setOrientation(1);root.addView(results);
        shape=state==null?WeatherData.shape(this,id):state.getString("shape","Rounded");
        if(WeatherWidget.type(this,id)==WeatherWidget.class){
            classic=new CheckBox(this);classic.setText("Classic monochrome card");root.addView(classic);
            classic.setChecked(state==null?WeatherData.prefs(this).getBoolean(id+"classic",false):state.getBoolean("classic"));
            ShapePicker picker=new ShapePicker(this,WidgetAppearance.SHAPES,shape,value->shape=value);root.addView(picker);
            picker.setVisibility(classic.isChecked()?View.VISIBLE:View.GONE);
            classic.setOnCheckedChangeListener((button,on)->picker.setVisibility(on?View.VISIBLE:View.GONE));
        }
        if(WeatherWidget.type(this,id)==GlanceWidget.class)PhotoUi.text(this,root,"Tap the date for Calendar or the temperature for weather. Swipe the opened weather card to change city.",14);
        else
        PhotoUi.text(this,root,"Invisible edge zones: tap the left quarter for the previous city, the right quarter for the next, or the middle half to open weather. Horizontal swipes switch cities in the opened weather card; on the home screen they switch launcher pages.",14);
        PhotoUi.text(this,root,"Weather data: Open-Meteo (CC BY 4.0). Location search: GeoNames via Open-Meteo. Searches and selected coordinates are sent to Open-Meteo; GPS access is not needed.",12);
        PhotoUi.button(this,root,"About Open-Meteo",v->startActivity(new Intent(Intent.ACTION_VIEW,android.net.Uri.parse("https://open-meteo.com/"))));
        PhotoUi.button(this,outer,"Save & refresh",v->save());
    }
    private void updateLabels(){for(int i=0;i<2;i++)if(labels[i]!=null){labels[i].setText("City "+(i+1)+": "+(chosen[i]==null?"Not selected":chosen[i].label));labels[i].setVisibility(i==1&&!second.isChecked()?android.view.View.GONE:android.view.View.VISIBLE);}}
    private void search() {
        String text=query.getText().toString().trim();if(text.length()<2){status.setText("Enter at least 2 characters.");return;}
        int current=++generation,target=slot.getCheckedRadioButtonId()==101?1:0;if(search!=null)search.cancel(true);
        results.removeAllViews();status.setText("Searching…");
        search=worker.submit(()->{try{List<WeatherData.City> found=WeatherData.search(text);runOnUiThread(()->{if(isDestroyed()||current!=generation)return;status.setText(found.isEmpty()?"No cities found. Try another spelling.":"Select a result for City "+(target+1)+":");for(WeatherData.City city:found)PhotoUi.button(this,results,city.label,v->{chosen[target]=city;updateLabels();results.removeAllViews();status.setText("City "+(target+1)+" selected.");});});}catch(Exception e){runOnUiThread(()->{if(!isDestroyed()&&current==generation)status.setText("Could not search. Check your connection and try again.");});}});
    }
    private void save() {
        if(chosen[0]==null || second.isChecked()&&chosen[1]==null){status.setText("Select "+(chosen[0]==null?"City 1":"City 2")+" from the search results.");return;}
        if(second.isChecked()&&chosen[0].key().equals(chosen[1].key())){status.setText("Choose two different cities.");return;}
        if(!WeatherWidget.owns(this,id)){finish();return;}
        List<WeatherData.City> cities=new ArrayList<>();cities.add(chosen[0]);if(second.isChecked())cities.add(chosen[1]);
        if(classic!=null)WeatherData.prefs(this).edit().putBoolean(id+"classic",classic.isChecked()).apply();
        WeatherData.save(this,id,cities,shape);WeatherWidget.render(this,id);WeatherJob.schedule(this);WeatherData.prefs(this).edit().remove("lastRequest").apply();WeatherJob.request(this);
        setResult(RESULT_OK,new Intent().putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,id));finish();
    }
    @Override protected void onSaveInstanceState(Bundle out){super.onSaveInstanceState(out);List<WeatherData.City> list=new ArrayList<>();if(chosen[0]!=null){list.add(chosen[0]);if(chosen[1]!=null)list.add(chosen[1]);}out.putString("cities",WeatherData.encode(list));out.putBoolean("second",second.isChecked());out.putString("shape",shape);if(classic!=null)out.putBoolean("classic",classic.isChecked());}
    @Override protected void onDestroy(){generation++;worker.shutdownNow();super.onDestroy();}
}
