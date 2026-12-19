package local.monochrome.widget;

import android.appwidget.AppWidgetManager;
import android.content.Context;
import android.graphics.*;
import android.os.Bundle;
import android.util.LruCache;
import android.view.View;
import android.widget.ImageView;
import android.widget.RemoteViews;

/** Neutral Material surfaces. Content stays inset from curved edges. */
final class WidgetAppearance {
    static final String[] SHAPES={"Rounded", "Circle", "Capsule", "Arch", "Pebble", "Soft star", "Bloom", "Scallop", "Clover", "Flower"};
    private static final LruCache<String,Bitmap> CACHE=new LruCache<String,Bitmap>(4*1024*1024) {
        @Override protected int sizeOf(String key,Bitmap value) {return value.getByteCount();}
    };
    static String shape(Context c,String kind) {return c.getSharedPreferences("appearance",0).getString(kind,"Rounded");}
    static void save(Context c,String kind,String shape) {c.getSharedPreferences("appearance",0).edit().putString(kind,shape).apply();}
    static Bitmap remoteSurface(String shape,int w,int h) {
        float scale=Math.min(1f,256f/Math.max(w,h));
        return surface(shape,Math.max(1,Math.round(w*scale)),Math.max(1,Math.round(h*scale)));
    }
    static synchronized Bitmap surface(String shape,int w,int h) {
        String key=shape+":"+w+":"+h;Bitmap cached=CACHE.get(key);if(cached!=null)return cached;
        Bitmap bitmap=Bitmap.createBitmap(w,h,Bitmap.Config.ARGB_8888);Canvas canvas=new Canvas(bitmap);
        Path path=new Path();float a=Math.min(w,h), radius=a*.23f;
        if("Capsule".equals(shape)) radius=a/2;
        if(MaterialShape.decorative(shape)) {
            float[] points=MaterialShape.points(shape,w,h,false);path.moveTo(points[0],points[1]);
            for(int i=2;i<points.length;i+=2) path.lineTo(points[i],points[i+1]);path.close();
        }
        else if("Oval".equals(shape)) path.addOval(new RectF(0,0,w,h),Path.Direction.CW);
        else if("Circle".equals(shape)) path.addCircle(w/2f,h/2f,Math.min(w,h)/2f,Path.Direction.CW);
        else if("Arch".equals(shape)) {float top=Math.min(w/2f,h*.65f);path.addRoundRect(new RectF(0,0,w,h),new float[]{top,top,top,top,a*.14f,a*.14f,a*.14f,a*.14f},Path.Direction.CW);}
        else if("Pebble".equals(shape)) path.addRoundRect(new RectF(0,0,w,h),new float[]{a*.48f,a*.48f,a*.13f,a*.13f,a*.48f,a*.48f,a*.13f,a*.13f},Path.Direction.CW);
        else path.addRoundRect(new RectF(0,0,w,h),radius,radius,Path.Direction.CW);
        Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);paint.setColor(0xff242424);canvas.drawPath(path,paint);CACHE.put(key,bitmap);return bitmap;
    }
    static int[] padding(String shape,String kind,int w,int h,float density) {
        if ("Circle".equals(shape)) {
            float inside=Math.min(w,h)*.70f;return new int[]{(int)Math.ceil((w-inside)/2),(int)Math.ceil((h-inside)/2)};
        }
        if (MaterialShape.decorative(shape)) {
            float inset=MaterialShape.inset(shape,w,h);
            return new int[]{(int)Math.ceil(w*inset),(int)Math.ceil(h*inset)};
        }
        if ("streak".equals(kind)) {
            int inset="Rounded".equals(shape) ? Math.round(6*density) : Math.max(Math.round(4*density), (int)Math.ceil(Math.min(w,h)*.16f));
            return new int[]{inset,inset};
        }
        int base=Math.round(("calendar".equals(kind)?6:"modes".equals(kind)?8:10)*density);
        int x=base,y=base;float a=Math.min(w,h);
        if("Capsule".equals(shape)) {if(w>=h)x=Math.max(x,Math.round(a*.24f));else y=Math.max(y,Math.round(a*.24f));}
        if("Arch".equals(shape)) {x=Math.max(x,Math.round(Math.min(w/2f,h*.65f)*.38f));y=Math.max(y,Math.round(a*.16f));}
        if("Pebble".equals(shape)) {x=Math.max(x,Math.round(a*.17f));y=Math.max(y,Math.round(a*.12f));}
        return new int[]{x,y};
    }
    static void update(Context c,int[] ids,RemoteViews views,String kind) {
        AppWidgetManager manager=AppWidgetManager.getInstance(c);String shape=shape(c,kind);float d=c.getResources().getDisplayMetrics().density;
        for(int id:ids) {
            Bundle options=manager.getAppWidgetOptions(id);
            boolean landscape=c.getResources().getConfiguration().orientation==android.content.res.Configuration.ORIENTATION_LANDSCAPE;
            int w=Math.max("streak".equals(kind)?48:110,Math.min(600,options.getInt(landscape?AppWidgetManager.OPTION_APPWIDGET_MAX_WIDTH:AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH,"status".equals(kind)?280:"streak".equals(kind)?82:164)));
            int h=Math.max(48,Math.min(600,options.getInt(landscape?AppWidgetManager.OPTION_APPWIDGET_MIN_HEIGHT:AppWidgetManager.OPTION_APPWIDGET_MAX_HEIGHT,"status".equals(kind)?156:82)));
            float scale=Math.min(2f,640f/Math.max(w,h));
            RemoteViews rendered=views.clone();
            rendered.setImageViewBitmap(R.id.widget_surface,surface(shape,(int)(w*scale),(int)(h*scale)));
            int[] p=padding(shape,kind,Math.round(w*d),Math.round(h*d),d);
            rendered.setViewPadding(R.id.widget_content,p[0],p[1],p[0],p[1]);manager.updateAppWidget(id,rendered);
        }
    }
    static void preview(Context c,View view,String kind) {
        if(view.getWidth()==0) {view.post(() -> {if(view.getWidth()>0)preview(c,view,kind);});return;}
        String shape=shape(c,kind);int w=view.getWidth(),h=view.getHeight();float scale=Math.min(1f,640f/Math.max(w,h));
        ((ImageView)view.findViewById(R.id.widget_surface)).setImageBitmap(surface(shape,Math.max(1,(int)(w*scale)),Math.max(1,(int)(h*scale))));
        int[] p=padding(shape,kind,w,h,c.getResources().getDisplayMetrics().density);view.findViewById(R.id.widget_content).setPadding(p[0],p[1],p[0],p[1]);
    }
    static void refresh(Context c) {StatusWidget.render(c);ModeWidget.render(c);}
}
