package local.monochrome.widget;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.view.View;
import android.widget.*;

public class AppearanceActivity extends Activity {
    private LinearLayout installed;
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);LinearLayout outer=PhotoUi.root(this);ScrollView scroll=new ScrollView(this);outer.addView(scroll);
        LinearLayout root=new LinearLayout(this);root.setOrientation(1);scroll.addView(root);
        PhotoUi.text(this,root,"Widget shapes",28);
        PhotoUi.text(this,root,"Try soft stars, blooms, scallops and clovers, or a simple rounded surface. Choose a shape for every widget. Activity widgets share a shape by type; clocks and weather have individual settings.",14);
        row(root,"GitHub + Server","status",R.layout.widget,156);
        row(root,"Contributions · 26 weeks","calendar",R.layout.calendar_widget,82);
        row(root,"GitHub streak · 1 × 1","streak",R.layout.streak_widget,82);
        row(root,"Code / Life","modes",R.layout.modes_widget,82);
        PhotoUi.button(this,root,"Photo shapes & album",v -> startActivity(new Intent(this,PhotoSettingsActivity.class)));
        installed=new LinearLayout(this);installed.setOrientation(1);root.addView(installed);
        PhotoUi.button(this,root,"Done",v -> finish());
    }
    @Override public void onResume() {
        super.onResume();if(installed==null)return;installed.removeAllViews();
        PhotoUi.text(this,installed,"Clocks & weather · installed widgets",20);
        android.appwidget.AppWidgetManager manager=android.appwidget.AppWidgetManager.getInstance(this);int total=0;
        for(Class<?> cls:new Class<?>[]{PixelClockWidget.class,IosClockWidget.class,WorldWidget.class,WeatherWidget.class,GlanceWidget.class,ConditionsWidget.class}) {
            for(int id:manager.getAppWidgetIds(new android.content.ComponentName(this,cls))) {
                total++;boolean weather=WeatherWidget.class.isAssignableFrom(cls);String title=cls==GlanceWidget.class?"At a glance":cls==ConditionsWidget.class?"Current weather":cls==WorldWidget.class?"World clock":weather?"Weather":cls==IosClockWidget.class?"Stretch clock":"Analog clock";
                if(weather){java.util.List<WeatherData.City> cities=WeatherData.cities(this,id);for(WeatherData.City city:cities)title+=" · "+city.name;}
                PhotoUi.button(this,installed,title+" (#"+id+")",v->startActivity(new Intent(this,weather?WeatherSettingsActivity.class:cls==WorldWidget.class?WorldSettingsActivity.class:ClockSettingsActivity.class).putExtra(android.appwidget.AppWidgetManager.EXTRA_APPWIDGET_ID,id)));
            }
        }
        if(total==0)PhotoUi.text(this,installed,"Add a clock or weather widget from the home screen of LetWidgets first. Each installed copy will appear here with its own shape settings.",14);
    }
    private void row(LinearLayout root,String title,String kind,int layout,int height) {
        PhotoUi.text(this,root,title,18);View preview=getLayoutInflater().inflate(layout,root,false);
        root.addView(preview,new LinearLayout.LayoutParams("status".equals(kind)?-1:PhotoUi.dp(this,"streak".equals(kind)?82:180),PhotoUi.dp(this,height)));
        android.content.SharedPreferences p=StatusWidget.prefs(this);
        if("calendar".equals(kind))((ImageView)preview.findViewById(R.id.mini_graph)).setImageBitmap(ContributionGraph.mini(p.getString("calendar",""),false));
        if("status".equals(kind))((ImageView)preview.findViewById(R.id.contributions)).setImageBitmap(ContributionGraph.bitmap(p.getString("calendar","")));
        if("streak".equals(kind)){((TextView)preview.findViewById(R.id.streak_number)).setText(StreakWidget.result(p).display());((TextView)preview.findViewById(R.id.streak_detail)).setText(StreakWidget.caption(p));}
        WidgetAppearance.preview(this,preview,kind);
        root.addView(new ShapePicker(this,WidgetAppearance.SHAPES,WidgetAppearance.shape(this,kind),shape -> {
            WidgetAppearance.save(this,kind,shape);WidgetAppearance.preview(this,preview,kind);WidgetAppearance.refresh(this);
        }));
    }
}
