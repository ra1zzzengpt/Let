package local.monochrome.widget;

import android.appwidget.*;
import android.content.*;
import android.os.Bundle;
import android.widget.RemoteViews;

/** Native launcher views keep ticking between provider updates. */
abstract class SizedWidget extends AppWidgetProvider {
    abstract RemoteViews views(Context c,int id,int w,int h);
    void render(Context c,int id){WidgetSizes.update(c,id,(w,h)->views(c,id,w,h));}
    @Override public void onUpdate(Context c,AppWidgetManager manager,int[] ids){for(int id:ids)render(c,id);}
    @Override public void onAppWidgetOptionsChanged(Context c,AppWidgetManager manager,int id,Bundle options){render(c,id);}
    @Override public void onReceive(Context c,Intent intent){
        String action=intent.getAction();
        if(action!=null && action.startsWith("android.appwidget.")){super.onReceive(c,intent);return;}
        AppWidgetManager manager=AppWidgetManager.getInstance(c);
        onUpdate(c,manager,manager.getAppWidgetIds(new ComponentName(c,getClass())));
    }
}
