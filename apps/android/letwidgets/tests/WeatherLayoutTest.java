package local.monochrome.widget;
public class WeatherLayoutTest {
    static int checks;
    static void check(boolean value,String what){checks++;if(!value)throw new AssertionError(what);}
    public static void main(String[] args) {
        check(WeatherLayout.narrow(64,144),"1×2 column");
        check(WeatherLayout.narrow(82,180),"larger 1×2 column");
        check(!WeatherLayout.narrow(164,72),"2×1 strip");
        check(!WeatherLayout.narrow(180,180),"2×2 card");
        for(String shape:new String[]{"Rounded","Circle","Capsule","Arch","Pebble","Soft star","Bloom","Scallop","Clover","Flower"}) {
            for(int width:new int[]{48,64,72,82,100,120})for(int height:new int[]{110,144,180,220}) {
                int[] p=WeatherLayout.insets(shape,width,height);int w=width-2*p[0],h=height-2*p[1];
                check(w>=24&&h>=40,"content bounds: "+shape);
                int fixed=36+(WeatherLayout.icon(h)?20:0)+(WeatherLayout.detail(h)?24:0)+(WeatherLayout.timestamp(h)?22:0);
                check(h-fixed>=12,"space for negative temperature: "+shape+" "+width+"×"+height);
            }
        }
        check(ClockGeometry.distortion(1)==0,"undistorted font preferred");
        check(ClockGeometry.distortion(1.05f)<ClockGeometry.distortion(1.8f),"choose closest height master");
        check(WeatherLayout.strip(124)&&!WeatherLayout.strip(117),"hourly row only on tall cards");
        System.out.println("WeatherLayoutTest: "+checks+" checks passed (1×2, 2×1, shapes, text budget, font fit)");
    }
}
