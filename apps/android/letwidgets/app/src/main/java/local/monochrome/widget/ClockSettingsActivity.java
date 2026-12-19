package local.monochrome.widget;
import android.app.Activity;
import android.appwidget.AppWidgetManager;
import android.content.*;
import android.os.Bundle;
import android.view.View;
import android.widget.*;
public class ClockSettingsActivity extends Activity {
    private int id;private String shape,style;private boolean digital;private CheckBox panel;private View preview;
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);setResult(RESULT_CANCELED);id=getIntent().getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,-1);
        if(!PixelClockWidget.owns(this,id)){finish();return;}
        digital=PixelClockWidget.digital(this,id);shape=state==null?PixelClockWidget.shape(this,id):state.getString("shape");style=state==null?PixelClockWidget.style(this,id):state.getString("style");
        LinearLayout outer=PhotoUi.root(this);ScrollView scroll=new ScrollView(this);outer.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));LinearLayout root=new LinearLayout(this);root.setOrientation(1);scroll.addView(root);
        PhotoUi.text(this,root,digital?"Stretch clock":"Analog clock",26);
        PhotoUi.text(this,root,digital?"Let Display: light, open numerals and round colon dots. Resize for narrow, tall digits; the strokes keep their fine proportions. No date. Tap to open alarms.":"Pixel-style hands and faces in black, white and gray. Tap the clock to open alarms.",15);
        preview=getLayoutInflater().inflate(digital?R.layout.ios_clock:R.layout.analog_bloom,root,false);root.addView(preview,new LinearLayout.LayoutParams(-1,PhotoUi.dp(this,260)));
        panel=new CheckBox(this);panel.setText("Show shaped background");panel.setChecked(state==null?PixelClockWidget.prefs(this).getBoolean(id+"panel",false):state.getBoolean("panel"));if(digital)root.addView(panel);
        panel.setOnCheckedChangeListener((b,on)->render());
        if(!digital) {
            PhotoUi.text(this,root,"Face",18);RadioGroup faces=new RadioGroup(this);
            for(String name:new String[]{"Minimal","Numeral","Outline"}){RadioButton button=new RadioButton(this);button.setId(View.generateViewId());button.setText(name);faces.addView(button);button.setChecked(name.equals(style));button.setOnCheckedChangeListener((b,on)->{if(on){style=name;render();}});}root.addView(faces);
        }
        PhotoUi.text(this,root,"Shape",18);root.addView(new ShapePicker(this,WidgetAppearance.SHAPES,shape,value->{shape=value;if(digital)panel.setChecked(true);render();}));
        PhotoUi.text(this,root,"You can reopen these settings from LetWidgets → Widget shapes, or the launcher's widget edit control.",14);
        PhotoUi.button(this,outer,"Save",v->{PixelClockWidget.prefs(this).edit().putString(id+"shape",shape).putString(id+"style",style).putBoolean(id+"panel",panel.isChecked()).apply();PixelClockWidget.render(this,id);setResult(RESULT_OK,new Intent().putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,id));finish();});
        preview.addOnLayoutChangeListener((v,l,t,r,b,ol,ot,or,ob)->{if(r-l!=or-ol||b-t!=ob-ot)render();});preview.post(this::render);
    }
    private void render() {
        if(preview==null||panel==null||preview.getWidth()==0)return;
        int w=preview.getWidth(),h=preview.getHeight();ImageView face=preview.findViewById(R.id.clock_surface);
        if(digital){face.setImageBitmap(panel.isChecked()?WidgetAppearance.surface(shape,w,h):null);int[] p=panel.isChecked()?WidgetAppearance.padding(shape,"clock",w,h,getResources().getDisplayMetrics().density):new int[]{8,8};TextClock digits=preview.findViewById(R.id.clock_digits);digits.setPadding(p[0],p[1],p[0],p[1]);ClockFace.sizeDigital(digits,w-2*p[0],h-2*p[1]);}
        else {face.setImageBitmap(ClockFace.dial(shape,style,Math.min(640,Math.min(w,h))));
            // Inflate the matching native hand variant only when the face style changes.
            boolean outline="Outline".equals(style);View clock=preview.findViewById(R.id.analog_clock);
            if(!Boolean.valueOf(outline).equals(clock.getTag())){android.view.ViewGroup parent=(android.view.ViewGroup)preview;View variant=getLayoutInflater().inflate(outline?R.layout.analog_outline:R.layout.analog_bloom,parent,false);View replacement=variant.findViewById(R.id.analog_clock);((android.view.ViewGroup)variant).removeView(replacement);parent.removeView(clock);replacement.setTag(outline);parent.addView(replacement);}
        }
    }
    @Override protected void onSaveInstanceState(Bundle out){super.onSaveInstanceState(out);out.putString("shape",shape);out.putString("style",style);if(panel!=null)out.putBoolean("panel",panel.isChecked());}
}
