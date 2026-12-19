package local.monochrome.widget;
/** Cell-independent layout decisions: portrait 1×2, horizontal 2×1, and larger cards. */
final class WeatherLayout {
    static boolean narrow(int width,int height){return height>=110 && (width<140 || width<190&&height>width*1.35f);}
    static int[] insets(String shape,int w,int h) {
        int x=6,y=8;float a=Math.min(w,h);
        if("Circle".equals(shape)){x=(int)Math.ceil(w*.15f);y=(int)Math.ceil(h*.15f);}
        else if(MaterialShape.decorative(shape)){float f=MaterialShape.inset(shape,w,h);x=(int)Math.ceil(w*f);y=(int)Math.ceil(h*f);}
        else if("Capsule".equals(shape)){if(h>w)y=Math.max(y,(int)Math.ceil(a*.22f));else x=Math.max(x,(int)Math.ceil(a*.22f));}
        else if("Arch".equals(shape)){x=Math.max(x,(int)Math.ceil(Math.min(w/2f,h*.65f)*.38f));y=Math.max(y,(int)Math.ceil(a*.16f));}
        else if("Pebble".equals(shape)){x=Math.max(x,(int)Math.ceil(a*.17f));y=Math.max(y,(int)Math.ceil(a*.12f));}
        return new int[]{Math.min(x,Math.max(0,(w-24)/2)),Math.min(y,Math.max(0,(h-40)/2))};
    }
    static boolean icon(int height){return height>=95;}
    static boolean detail(int height){return height>=160;}
    static boolean timestamp(int height){return height>=105;}
    /** Hourly row is only drawn when the card is tall enough to keep the temperature large. */
    static boolean strip(int height){return height>=118;}
}
