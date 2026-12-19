package local.monochrome.widget;

import android.app.PendingIntent;
import android.appwidget.*;
import android.content.*;
import android.graphics.Bitmap;
import android.os.Bundle;
import android.view.View;
import android.widget.RemoteViews;
import java.io.File;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class PhotoWidget extends AppWidgetProvider {
    static final ExecutorService WORK = Executors.newSingleThreadExecutor();
    static int[] ids(Context c) { return AppWidgetManager.getInstance(c).getAppWidgetIds(new ComponentName(c,PhotoWidget.class)); }
    static void refresh(Context c) { Context app=c.getApplicationContext(); WORK.execute(() -> renderAll(app,false)); PhotoJob.schedule(app); }
    static void renderAll(Context c, boolean tick) { for(int id:ids(c)) render(c,id,0,tick); }
    static PendingIntent activity(Context c,int id,Class<?> type,String name) {
        Intent i=new Intent(c,type).putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,id);
        if(name!=null) i.putExtra("photo",name);
        i.setData(android.net.Uri.parse("devwidgets://photo/"+id+"/"+(name==null?"settings":name)));
        return PendingIntent.getActivity(c,id,i,PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);
    }
    static void render(Context c,int id,int delta,boolean tick) {
        synchronized(PhotoStore.LOCK) {
            List<File> files=PhotoStore.files(c); SharedPreferences p=PhotoStore.prefs(c);
            int index=PhotoRotation.index(p.getInt("index_"+id,0),delta,files.size());
            long now=System.currentTimeMillis(), last=p.getLong("last_"+id,now);
            if(tick && PhotoRotation.due(now,last,p.getLong("interval",3600000L))) { index=PhotoRotation.index(index,1,files.size()); last=now; }
            if(delta!=0) last=now;
            p.edit().putInt("index_"+id,index).putLong("last_"+id,last).apply();
            RemoteViews v=new RemoteViews(c.getPackageName(),R.layout.photo_widget);
            PendingIntent settings=activity(c,id,PhotoSettingsActivity.class,null);
            v.setOnClickPendingIntent(R.id.photo_empty,settings);
            v.setViewVisibility(R.id.photo_empty,files.isEmpty()?View.VISIBLE:View.GONE);
            v.setViewVisibility(R.id.photo_touch_zones,files.isEmpty()?View.GONE:View.VISIBLE);
            if(!files.isEmpty()) {
                File file=files.get(index);
                Bundle options=AppWidgetManager.getInstance(c).getAppWidgetOptions(id);
                int width=Math.max(110,Math.min(600,options.getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH,220)));
                int height=Math.max(110,Math.min(600,options.getInt(AppWidgetManager.OPTION_APPWIDGET_MAX_HEIGHT,220)));
                float scale=Math.min(2f,720f/Math.max(width,height));
                try {
                    Bitmap b=PhotoRenderer.render(file,(int)(width*scale),(int)(height*scale),p.getString("shape","Rounded"),p.getBoolean("mono",true));
                    v.setImageViewBitmap(R.id.photo,b);
                    v.setContentDescription(R.id.photo_open,"Photo "+(index+1)+" of "+files.size()+". Open full screen.");
                    v.setOnClickPendingIntent(R.id.photo_open,activity(c,id,PhotoViewerActivity.class,file.getName()));
                } catch(Exception | OutOfMemoryError e) {
                    v.setOnClickPendingIntent(R.id.photo_open,settings);
                    v.setContentDescription(R.id.photo_open,"Photo unavailable. Open album settings.");
                    v.setViewVisibility(R.id.photo_empty,View.VISIBLE); v.setTextViewText(R.id.photo_empty,"Cannot display photo. Tap to manage album.");
                }
            }
            for(int step:new int[]{-1,1}) {
                Intent intent=new Intent(c,PhotoWidget.class).setAction(step<0?"PHOTO_PREVIOUS":"PHOTO_NEXT").putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,id);
                v.setOnClickPendingIntent(step<0?R.id.photo_previous:R.id.photo_next,PendingIntent.getBroadcast(c,id,intent,PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE));
            }
            AppWidgetManager.getInstance(c).updateAppWidget(id,v);
        }
    }
    @Override public void onReceive(Context c,Intent intent) {
        String action=intent.getAction();
        if("PHOTO_NEXT".equals(action)||"PHOTO_PREVIOUS".equals(action)) {
            int id=intent.getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,-1);
            for(int installed:ids(c)) if(installed==id) {
                PendingResult pending=goAsync(); WORK.execute(() -> { try { render(c,id,"PHOTO_NEXT".equals(action)?1:-1,false); } finally { pending.finish(); } }); break;
            }
        } else if(Intent.ACTION_BOOT_COMPLETED.equals(action)||Intent.ACTION_MY_PACKAGE_REPLACED.equals(action)) {
            PhotoJob.schedule(c); dispatch(c);
        } else super.onReceive(c,intent);
    }
    private void dispatch(Context c) { PendingResult pending=goAsync(); WORK.execute(() -> { try {renderAll(c,false);} finally {pending.finish();} }); }
    @Override public void onUpdate(Context c,AppWidgetManager manager,int[] ids) { PhotoJob.schedule(c); dispatch(c); }
    @Override public void onAppWidgetOptionsChanged(Context c,AppWidgetManager m,int id,Bundle options) { dispatch(c); }
    @Override public void onDeleted(Context c,int[] ids) { SharedPreferences.Editor e=PhotoStore.prefs(c).edit(); for(int id:ids) {e.remove("index_"+id); e.remove("last_"+id);} e.apply(); }
    @Override public void onDisabled(Context c) { PhotoJob.cancel(c); }
}
