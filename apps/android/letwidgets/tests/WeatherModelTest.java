package local.monochrome.widget;
public class WeatherModelTest {
    private static int checks;
    private static void check(boolean value,String what){checks++;if(!value)throw new AssertionError(what);}
    public static void main(String[] args) {
        check(WeatherModel.condition(0,true).equals("Clear sky"),"day");
        check(WeatherModel.condition(0,false).equals("Clear night"),"night");
        int[] codes={0,1,2,3,45,48,51,53,55,56,57,61,63,65,66,67,71,73,75,77,80,81,82,85,86,95,96,99};
        for(int code:codes)check(!WeatherModel.condition(code,true).contains("unavailable"),"WMO "+code);
        check(WeatherModel.condition(-1,true).contains("unavailable"),"unknown is not sunshine");
        check(WeatherModel.condition(66,true).equals("Freezing rain"),"freezing rain");
        check(WeatherModel.temperature(-12.2).equals("-12°"),"negative temperature");
        check(WeatherModel.temperature(Double.NaN).equals("—°"),"missing temperature");
        check(WeatherModel.temperature(Double.POSITIVE_INFINITY).equals("—°"),"nonfinite temperature");
        check(WeatherModel.next(0,0)==0&&WeatherModel.next(0,1)==0,"one or no city");
        check(WeatherModel.next(0,2)==1&&WeatherModel.next(1,2)==0,"two city wrap");
        check(WeatherModel.next(-1,2)==0,"invalid page recovery");
        check(WeatherModel.coordinates(90,-180)&&WeatherModel.coordinates(-90,180),"coordinate boundaries");
        check(!WeatherModel.coordinates(91,0)&&!WeatherModel.coordinates(0,-181)&&!WeatherModel.coordinates(Double.NaN,0),"invalid coordinates");
        long now=10000000;
        check(!WeatherModel.stale(now,now),"fresh cache");
        check(!WeatherModel.stale(now-5400000,now),"90 minute boundary");
        check(WeatherModel.stale(now-5400001,now),"stale cache");
        check(WeatherModel.stale(0,now)&&WeatherModel.stale(now+1,now),"missing or clock rollback");
        check(WeatherModel.move(0,-1,2)==1&&WeatherModel.move(1,1,2)==0,"invisible edges wrap both ways");
        check(WeatherModel.move(Integer.MAX_VALUE,1,2)==0,"page overflow");
        for(int width:new int[]{48,110,164,250,350,600,800})for(int height:new int[]{48,60,82,110,164,300,600,800}) {
            float size=ClockGeometry.textSize(height,116),textWidth=size*2.7f;
            float scale=ClockGeometry.widthScale(width,textWidth);
            check(Math.abs(size*1.16f-height)<.01f,"clock fills height "+height);
            check(Math.abs(textWidth*scale-width)<.01f,"clock fills width "+width);
        }
        float small=ClockGeometry.textSize(100,116),tall=ClockGeometry.textSize(400,116);
        check(Math.abs(tall/small-4)<.001f,"four times taller, same width");
        check(ClockGeometry.widthScale(164,tall*2.7f)<ClockGeometry.widthScale(164,small*2.7f),"taller clock compresses digits horizontally");
        check(ClockGeometry.textSize(101,116)>small && ClockGeometry.textSize(101,116)<tall,"continuous height rather than presets");
        System.out.println("WeatherModelTest: "+checks+" checks passed (WMO, city navigation, invalid data, cache age, clock bounds)");
    }
}
