package local.monochrome.widget;
import android.graphics.*;
/** Pixel-inspired face: a round dial with minute ticks, broad hour hand and slender minute hand. */
final class ClockFace {
    private static final android.util.LruCache<String,Bitmap> CACHE=new android.util.LruCache<String,Bitmap>(2*1024*1024){
        @Override protected int sizeOf(String key,Bitmap value){return value.getByteCount();}
    };
    /** Fraction of the half-size that stays inside the current contour. */
    static float inset(String shape) {
        if(!MaterialShape.decorative(shape))return 1f;
        double amplitude=.12;
        if("Soft star".equals(shape))amplitude=.17;
        else if("Bloom".equals(shape))amplitude=.10;
        else if("Scallop".equals(shape))amplitude=.06;
        else if("Clover".equals(shape))amplitude=.14;
        // Radius at the deepest notch of the contour.
        return (float)(1-2*amplitude);
    }
    static synchronized Bitmap dial(String shape,String style,int size) {
        String key=shape+":"+style+":"+size;Bitmap cached=CACHE.get(key);if(cached!=null)return cached;
        Bitmap b=WidgetAppearance.surface(shape,size,size).copy(Bitmap.Config.ARGB_8888,true);
        Canvas c=new Canvas(b);Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);p.setColor(0xff353535);p.setXfermode(new PorterDuffXfermode(PorterDuff.Mode.SRC_IN));c.drawRect(0,0,size,size,p);p.setXfermode(null);
        c.scale(size/200f,size/200f);
        float f=inset(shape),cx=100f,cy=100f,ring=91f*f;
        p.setStyle(Paint.Style.STROKE);p.setStrokeCap(Paint.Cap.ROUND);
        p.setColor(0xff767676);p.setStrokeWidth(1.5f);c.drawCircle(cx,cy,ring,p);
        if(!"Numeral".equals(style)) {
            float outer=ring-2.4f;
            for(int i=0;i<60;i++) {
                boolean major=i%5==0;
                double a=Math.toRadians(i*6-90);
                float inner=outer-(major?14f:4.6f)*Math.max(.82f,f);
                p.setColor(major?0xffeeeeee:0xff8a8a8a);
                p.setStrokeWidth(major?3.2f:1.6f);
                c.drawLine(cx+(float)Math.cos(a)*inner,cy+(float)Math.sin(a)*inner,
                           cx+(float)Math.cos(a)*outer,cy+(float)Math.sin(a)*outer,p);
            }
        }
        if("Numeral".equals(style)) {
            p.setStyle(Paint.Style.FILL);p.setColor(0xffc7c7c7);p.setTypeface(Typeface.create("sans-serif-condensed",Typeface.NORMAL));p.setTextAlign(Paint.Align.CENTER);
            // Scale the cardinals with the ring so decorative faces never clip them.
            float radius=ring*.72f,font=Math.max(16f,38f*f),dy=font*.35f;
            p.setTextSize(font);
            c.drawText("12",cx,cy-radius+dy,p);c.drawText("3",cx+radius,cy+dy,p);
            c.drawText("6",cx,cy+radius+dy,p);c.drawText("9",cx-radius,cy+dy,p);
        }
        CACHE.put(key,b);return b;
    }
    static void sizeDigital(android.widget.TextClock clock,int width,int height) {
        ClockTypography.Fit fit=ClockTypography.fit(clock.getContext(),width,height);
        clock.setTypeface(fit.typeface);clock.setFontFeatureSettings("tnum");
        clock.setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX,fit.size);clock.setTextScaleX(fit.scale);
    }
}
