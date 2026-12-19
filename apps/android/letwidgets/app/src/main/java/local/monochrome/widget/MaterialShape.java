package local.monochrome.widget;

/** Smooth original contours inspired by playful clock faces; no bitmap assets. */
final class MaterialShape {
    static boolean decorative(String shape) {
        return "Soft star".equals(shape) || "Bloom".equals(shape) || "Scallop".equals(shape)
            || "Clover".equals(shape) || "Flower".equals(shape);
    }
    static float inset(String shape, int width, int height) {
        if (Math.max(width,height) > Math.min(width,height)*1.3f) return .18f;
        return "Soft star".equals(shape) ? .28f : "Clover".equals(shape) ? .26f : .24f;
    }
    static float[] points(String shape, int width, int height, boolean preserveAspect) {
        if (!decorative(shape) || width<=0 || height<=0) throw new IllegalArgumentException("Invalid shape or size");
        int lobes=8; double amplitude=.12, phase=0;
        if ("Soft star".equals(shape)) {lobes=5;amplitude=.17;phase=Math.PI/2;}
        else if ("Bloom".equals(shape)) {lobes=6;amplitude=.10;}
        else if ("Scallop".equals(shape)) {lobes=12;amplitude=.06;}
        else if ("Clover".equals(shape)) {lobes=4;amplitude=.14;phase=Math.PI/4;}
        boolean wide=!preserveAspect && Math.max(width,height)>Math.min(width,height)*1.3;
        if (wide) amplitude=Math.min(amplitude,.08);
        double rx=(preserveAspect?Math.min(width,height):width)/2.0;
        double ry=(preserveAspect?Math.min(width,height):height)/2.0;
        float[] points=new float[720*2];
        for(int i=0;i<720;i++) {
            double angle=2*Math.PI*i/720, radius=1-amplitude+amplitude*Math.cos(lobes*(angle+phase));
            double x=Math.cos(angle),y=Math.sin(angle);
            // Wide data widgets use flatter sides so their text stays comfortably inside.
            if(wide) {x=Math.copySign(Math.pow(Math.abs(x),.55),x);y=Math.copySign(Math.pow(Math.abs(y),.55),y);}
            points[2*i]=(float)(width/2.0+rx*radius*x);
            points[2*i+1]=(float)(height/2.0+ry*radius*y);
        }
        return points;
    }
}
