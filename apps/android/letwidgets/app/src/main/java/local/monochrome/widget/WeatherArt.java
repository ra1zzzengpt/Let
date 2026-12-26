package local.monochrome.widget;
import android.content.Context;
import android.graphics.*;
import org.json.*;
/** Small vector-like weather illustrations; no emoji/font dependency in the launcher. */
final class WeatherArt {
    static Bitmap icon(Context context,int code,boolean day) {
        Bitmap b=Bitmap.createBitmap(128,128,Bitmap.Config.ARGB_8888);Canvas c=new Canvas(b);Paint p=new Paint(3);
        if(code<0){p.setColor(context.getColor(R.color.pixel_accent));p.setTextSize(76);p.setTextAlign(Paint.Align.CENTER);c.drawText("?",64,90,p);return b;}
        boolean clear=code<=2;
        if(clear) {
            if(code==0)c.translate(10,16);
            p.setColor(day?0xffffc447:0xffb0d5ff);c.drawCircle(54,48,day?31:38,p);
            if(!day){p.setXfermode(new PorterDuffXfermode(PorterDuff.Mode.CLEAR));c.drawCircle(68,36,26,p);p.setXfermode(null);}
            else {p.setStrokeWidth(5);p.setStrokeCap(Paint.Cap.ROUND);for(int i=0;i<8;i++){double a=i*Math.PI/4;c.drawLine(54+(float)Math.cos(a)*36,48+(float)Math.sin(a)*36,54+(float)Math.cos(a)*43,48+(float)Math.sin(a)*43,p);}}
        }
        if(code>0) {
            boolean light=(context.getResources().getConfiguration().uiMode&android.content.res.Configuration.UI_MODE_NIGHT_MASK)==android.content.res.Configuration.UI_MODE_NIGHT_NO;
            p.setColor(code>=51?0xff80a8de:light?0xff80afe5:0xffc7e4ff);c.drawRoundRect(22,57,116,91,17,17,p);c.drawCircle(49,58,22,p);c.drawCircle(80,51,29,p);
            p.setColor(code>=71&&code<=77||code==85||code==86?0xffafdfff:0xff599df9);p.setStrokeWidth(5);p.setStrokeCap(Paint.Cap.ROUND);
            if(code>=51 && code<=67 || code>=80 && code<=82)for(int i=0;i<3;i++)c.drawLine(40+i*25,103,34+i*25,115,p);
            if(code>=71 && code<=77 || code==85 || code==86)for(int i=0;i<3;i++){float x=37+i*28;c.drawLine(x-4,109,x+4,109,p);c.drawLine(x,105,x,113,p);}
            if(code>=95){p.setColor(0xffffbc25);Path path=new Path();path.moveTo(69,72);path.lineTo(53,99);path.lineTo(66,99);path.lineTo(58,124);path.lineTo(86,90);path.lineTo(71,90);path.close();c.drawPath(path,p);}
            if(code==45||code==48){c.drawLine(24,103,106,103,p);c.drawLine(36,115,94,115,p);}
        }
        return b;
    }
    /** Pixel-style hourly row: time, icon and temperature per column, drawn as one bitmap. */
    static Bitmap strip(Context context,JSONArray hours,int width,int height) {
        if(hours==null||hours.length()==0||width<=0||height<=0)return null;
        int count=Math.min(6,hours.length());
        Bitmap b=Bitmap.createBitmap(width,height,Bitmap.Config.ARGB_8888);Canvas c=new Canvas(b);
        Paint label=new Paint(Paint.ANTI_ALIAS_FLAG);label.setColor(0xffb8b8b8);label.setTextAlign(Paint.Align.CENTER);label.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));label.setTextSize(height*.24f);
        Paint temp=new Paint(Paint.ANTI_ALIAS_FLAG);temp.setColor(0xffeeeeee);temp.setTextAlign(Paint.Align.CENTER);temp.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));temp.setTextSize(height*.29f);
        Paint blit=new Paint(Paint.ANTI_ALIAS_FLAG|Paint.FILTER_BITMAP_FLAG);
        float cell=width/(float)count;
        for(int i=0;i<count;i++) {
            JSONObject item=hours.optJSONObject(i);if(item==null)continue;
            float x=cell*i+cell/2f;
            c.drawText(i==0?"Now":Integer.toString(item.optInt("h",0)),x,height*.22f,label);
            Bitmap icon=icon(context,item.optInt("code",-1),item.optBoolean("day",true));
            float size=Math.min(cell*.60f,height*.38f),top=height*.27f;
            c.drawBitmap(icon,null,new RectF(x-size/2f,top,x+size/2f,top+size),blit);
            c.drawText(WeatherModel.temperature(item.optDouble("temp",Double.NaN)),x,height*.99f,temp);
        }
        return b;
    }
}
