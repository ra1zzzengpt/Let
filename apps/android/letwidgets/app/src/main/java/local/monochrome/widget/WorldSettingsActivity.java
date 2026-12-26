package local.monochrome.widget;

import android.app.Activity;
import android.appwidget.AppWidgetManager;
import android.content.Intent;
import android.os.Bundle;
import android.widget.*;
import java.util.*;

public class WorldSettingsActivity extends Activity {
    private final ArrayList<String> chosen=new ArrayList<>();
    private LinearLayout list;
    private AutoCompleteTextView search;
    @Override public void onCreate(Bundle state){
        super.onCreate(state);setResult(RESULT_CANCELED);
        int id=getIntent().getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,-1);
        if(!WorldWidget.owns(this,id)){finish();return;}
        Collections.addAll(chosen,state==null?WorldWidget.zones(this,id):state.getStringArray("zones"));
        LinearLayout root=PhotoUi.root(this);
        PhotoUi.text(this,root,"World clock",26);
        PhotoUi.text(this,root,"Pick up to four cities. Tap a city to remove it.",14);
        search=new AutoCompleteTextView(this);search.setHint("Find city or time zone");search.setThreshold(1);search.setSingleLine();root.addView(search);
        List<String> zones=new ArrayList<>();
        // Keep original IDs so city names with underscores and nested regions round-trip.
        Map<String,String> ids=new HashMap<>();
        for(String z:TimeZone.getAvailableIDs()){
            if(z.equals("UTC")||z.contains("/")&&!z.startsWith("Etc/"))ids.put(z.replace('/',' ').replace('_',' '),z);
        }
        zones.addAll(ids.keySet());
        Collections.sort(zones);
        search.setAdapter(new ArrayAdapter<>(this,android.R.layout.simple_dropdown_item_1line,zones));
        search.setOnItemClickListener((parent,view,pos,row)->{
            String zone=ids.get((String)parent.getItemAtPosition(pos));
            if(chosen.size()==4){search.setError("Remove a city first");return;}
            if(!chosen.contains(zone))chosen.add(zone);
            search.setText("",false);showCities();
        });
        ScrollView scroll=new ScrollView(this);root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        list=new LinearLayout(this);list.setOrientation(1);scroll.addView(list);showCities();
        PhotoUi.button(this,root,"Save",v->{
            if(chosen.isEmpty()){search.setError("Select at least one city");return;}
            if(!WorldWidget.owns(this,id)){finish();return;}
            WorldWidget.prefs(this).edit().putString("zones"+id,String.join(",",chosen)).apply();
            new WorldWidget().render(this,id);
            setResult(RESULT_OK,new Intent().putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,id));finish();
        });
    }
    private void showCities(){
        list.removeAllViews();
        for(String zone:chosen)PhotoUi.button(this,list,zone.replace('_',' ')+"   ×",v->{chosen.remove(zone);showCities();});
    }
    @Override protected void onSaveInstanceState(Bundle out){super.onSaveInstanceState(out);out.putStringArray("zones",chosen.toArray(new String[0]));}
}
