package local.monochrome.widget;

import android.app.Activity;
import android.view.View;
import android.widget.*;
import java.util.ArrayList;
import java.util.List;

/** A small visual gallery, used only inside the app, never on the home screen. */
final class ShapePicker extends LinearLayout {
    interface Selection {void select(String shape);}
    private final List<LinearLayout> cells=new ArrayList<>();
    private final String[] names;
    private String selected;
    ShapePicker(Activity activity,String[] names,String selected,Selection selection) {
        super(activity);this.names=names;this.selected=selected;setOrientation(VERTICAL);
        for(int start=0;start<names.length;start+=3) {
            LinearLayout row=new LinearLayout(activity);addView(row,new LayoutParams(-1,-2));
            for(int index=start;index<Math.min(start+3,names.length);index++) {
                final String name=names[index];LinearLayout cell=new LinearLayout(activity);cell.setOrientation(VERTICAL);cell.setGravity(android.view.Gravity.CENTER);
                cell.setPadding(4,PhotoUi.dp(activity,8),4,PhotoUi.dp(activity,8));cell.setFocusable(true);cell.setClickable(true);cell.setContentDescription(name);
                LayoutParams params=new LayoutParams(0,-2,1);params.setMargins(3,3,3,3);row.addView(cell,params);cells.add(cell);
                ImageView icon=new ImageView(activity);icon.setImageBitmap(WidgetAppearance.surface(name,120,120));icon.setColorFilter(0xffd0d0d0,android.graphics.PorterDuff.Mode.SRC_IN);icon.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
                cell.addView(icon,new LayoutParams(PhotoUi.dp(activity,44),PhotoUi.dp(activity,44)));
                TextView label=new TextView(activity);label.setText(name);label.setTextColor(0xffeeeeee);label.setTextSize(12);label.setGravity(android.view.Gravity.CENTER);cell.addView(label);
                cell.setOnClickListener(v -> {select(name);selection.select(name);});
            }
        }
        updateSelection();
    }
    void select(String name) {selected=name;updateSelection();}
    private void updateSelection() {
        for(int i=0;i<cells.size();i++) {
            boolean active=names[i].equals(selected);LinearLayout cell=cells.get(i);
            cell.setSelected(active);cell.setBackgroundResource(active?R.drawable.mode_active:R.drawable.mode_idle);
            cell.setContentDescription(names[i]+(active?", selected":""));
        }
    }
    @Override public void setEnabled(boolean enabled) {
        super.setEnabled(enabled);
        if(cells!=null)for(LinearLayout cell:cells){cell.setEnabled(enabled);cell.setAlpha(enabled?1f:.45f);}
    }
}
