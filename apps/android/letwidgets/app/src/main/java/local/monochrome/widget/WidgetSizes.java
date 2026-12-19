package local.monochrome.widget;
import android.appwidget.AppWidgetManager;
import android.content.Context;
import android.os.Build;
import android.os.Bundle;
import android.util.SizeF;
import android.widget.RemoteViews;
import java.util.*;
final class WidgetSizes {
    interface Factory { RemoteViews create(int width,int height); }
    static int bound(int n) {return Math.max(48,Math.min(800,n));}
    static void update(Context c,int id,Factory factory) {
        AppWidgetManager manager=AppWidgetManager.getInstance(c); Bundle b=manager.getAppWidgetOptions(id);
        if(Build.VERSION.SDK_INT>=31) {
            ArrayList<SizeF> sizes=b.getParcelableArrayList(AppWidgetManager.OPTION_APPWIDGET_SIZES);
            if(sizes!=null && !sizes.isEmpty()) {
                Map<SizeF,RemoteViews> map=new LinkedHashMap<>();
                for(SizeF s:sizes) {if(s.getWidth()>0 && s.getHeight()>0)map.put(s,factory.create(bound((int)s.getWidth()),bound((int)s.getHeight())));if(map.size()==8)break;}
                if(!map.isEmpty()){manager.updateAppWidget(id,new RemoteViews(map));return;}
            }
        }
        RemoteViews portrait=factory.create(bound(b.getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH,180)),bound(b.getInt(AppWidgetManager.OPTION_APPWIDGET_MAX_HEIGHT,180)));
        RemoteViews landscape=factory.create(bound(b.getInt(AppWidgetManager.OPTION_APPWIDGET_MAX_WIDTH,280)),bound(b.getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_HEIGHT,110)));
        manager.updateAppWidget(id,new RemoteViews(landscape,portrait));
    }
}
