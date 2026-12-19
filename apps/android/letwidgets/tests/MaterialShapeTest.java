package local.monochrome.widget;

public class MaterialShapeTest {
    private static int checks;
    private static void check(boolean value) {checks++; if(!value)throw new AssertionError("Shape check "+checks);}
    private static boolean inside(float[] points,float x,float y) {
        boolean result=false;
        for(int i=0,j=points.length-2;i<points.length;j=i,i+=2) {
            float xi=points[i],yi=points[i+1],xj=points[j],yj=points[j+1];
            if((yi>y)!=(yj>y) && x<(xj-xi)*(y-yi)/(yj-yi)+xi)result=!result;
        }
        return result;
    }
    public static void main(String[] args) {
        for(String shape:new String[]{"Soft star","Bloom","Scallop","Clover","Flower"}) {
            for(int[] size:new int[][]{{48,48},{82,82},{164,82},{280,156},{100,280}}) {
                int w=size[0],h=size[1];float[] points=MaterialShape.points(shape,w,h,false);
                for(int i=0;i<points.length;i+=2)check(Float.isFinite(points[i])&&Float.isFinite(points[i+1])&&points[i]>=0&&points[i]<=w&&points[i+1]>=0&&points[i+1]<=h);
                check(inside(points,w/2f,h/2f));
                float inset=MaterialShape.inset(shape,w,h);
                for(float x:new float[]{w*inset,w*(1-inset)})for(float y:new float[]{h*inset,h*(1-inset)})check(inside(points,x,y));
                float[] photo=MaterialShape.points(shape,w,h,true);float radius=Math.min(w,h)/2f;
                for(int i=0;i<photo.length;i+=2)check(Math.abs(photo[i]-w/2f)<=radius+.001&&Math.abs(photo[i+1]-h/2f)<=radius+.001);
            }
        }
        check(!MaterialShape.decorative("Rounded"));
        try{MaterialShape.points("Clover",0,10,false);throw new AssertionError();}catch(IllegalArgumentException expected){}
        System.out.println("MaterialShapeTest: bounds, safe content insets and photo proportions passed for five contours at five sizes ("+checks+" checks)");
    }
}
