package local.monochrome.widget;

public final class PixelWidgetsTest {
    private static void check(boolean ok,String message){if(!ok)throw new AssertionError(message);}
    public static void main(String[] args){
        StopwatchState a=new StopwatchState();
        StopwatchState b=new StopwatchState();
        a.lap(100);
        check(!a.running() && a.laps==0,"ignore laps until start");
        a.toggle(1000);a.lap(1456);
        check(a.laps==1 && a.lastLap==456,"first lap");
        a.toggle(1750);
        check(a.value(1000000)==750,"pause across sleep");
        a.toggle(1000000);a.lap(1000350);
        check(a.laps==2 && a.lastLap==1100 && a.value(1000400)==1150,"resume keeps fractions");
        check(b.value(1000500)==0 && !b.running(),"independent stopwatch instances");
        a.reset();
        check(!a.running() && a.value(1000500)==0 && a.laps==0 && a.lastLap==0,"reset");
        check(WeatherModel.forecastCount(352,7,true)==6,"six days fit medium card");
        check(WeatherModel.forecastCount(390,7,true)==7,"full week on wide card");
        check(WeatherModel.forecastCount(150,8,false)==3,"narrow hourly row");
        check(WeatherModel.forecastCount(400,8,false)==6,"up to six hourly readings");
        check(WeatherModel.forecastCount(320,0,true)==0,"empty weather cache");
        check(WeatherModel.forecastCount(320,2,true)==2,"incomplete forecast");
        check(WeatherModel.hourLabel(0,false).equals("12a") && WeatherModel.hourLabel(12,false).equals("12p"),"midnight and noon");
        check(WeatherModel.hourLabel(23,true).equals("23:00"),"24 hour clock");
        System.out.println("PixelWidgetsTest: stopwatch, card sizes and forecast times passed");
    }
}
