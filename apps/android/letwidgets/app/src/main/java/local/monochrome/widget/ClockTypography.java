package local.monochrome.widget;
import android.content.Context;
import android.graphics.Paint;
import android.graphics.Typeface;
import java.text.DecimalFormatSymbols;
/** Height masters extend numeral stems while keeping the terminal strokes delicate. */
final class ClockTypography {
    private static final int[] FONTS={R.font.clock_display_100,R.font.clock_display_150,R.font.clock_display_200,R.font.clock_display_300,R.font.clock_display_400,R.font.clock_display_600,R.font.clock_display_800,R.font.clock_display_1200};
    private static final int[] LAYOUTS={R.layout.ios_clock_100,R.layout.ios_clock_150,R.layout.ios_clock_200,R.layout.ios_clock_300,R.layout.ios_clock_400,R.layout.ios_clock_600,R.layout.ios_clock_800,R.layout.ios_clock_1200};
    private static final Typeface[] CACHE=new Typeface[FONTS.length];
    private static synchronized Typeface font(Context c,int index){if(CACHE[index]==null)CACHE[index]=c.getResources().getFont(FONTS[index]);return CACHE[index];}
    static final class Fit {
        final int index;final float size,scale;final Typeface typeface;
        Fit(int index,float size,float scale,Typeface typeface){this.index=index;this.size=size;this.scale=scale;this.typeface=typeface;}
        int layout(){return LAYOUTS[index];}
    }
    static Fit fit(Context c,int width,int height) {
        Paint p=new Paint(3);p.setTextSize(100);p.setFontFeatureSettings("tnum");
        char zero=DecimalFormatSymbols.getInstance(c.getResources().getConfiguration().getLocales().get(0)).getZeroDigit();
        Fit best=null;double error=Double.POSITIVE_INFINITY;
        for(int i=0;i<FONTS.length;i++) {
            Typeface typeface=font(c,i);p.setTypeface(typeface);
            Paint.FontMetrics f=p.getFontMetrics();float size=ClockGeometry.textSize(height,f.descent-f.ascent);
            float widest=p.measureText("88:88");
            for(int digit=0;digit<10;digit++){String d=String.valueOf((char)(zero+digit));widest=Math.max(widest,p.measureText(d+d+":"+d+d));}
            float scale=ClockGeometry.widthScale(width,widest*size/100f);double candidate=ClockGeometry.distortion(scale);
            if(candidate<error){error=candidate;best=new Fit(i,size,scale,typeface);}
        }
        return best;
    }
}
