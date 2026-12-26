package local.monochrome.widget;
/** WMO categories and cache rules, independent of Android. */
final class WeatherModel {
    static String condition(int code,boolean day) {
        switch(code) {
            case 0:return day?"Clear sky":"Clear night";
            case 1:return "Mostly clear";case 2:return "Partly cloudy";case 3:return "Overcast";
            case 45:case 48:return "Fog";
            case 51:case 53:case 55:return "Drizzle";
            case 56:case 57:return "Freezing drizzle";
            case 61:case 63:case 65:return "Rain";
            case 66:case 67:return "Freezing rain";
            case 71:case 73:case 75:case 77:return "Snow";
            case 80:case 81:case 82:return "Rain showers";
            case 85:case 86:return "Snow showers";
            case 95:return "Thunderstorm";case 96:case 99:return "Thunderstorm / hail";
            default:return "Conditions unavailable";
        }
    }
    static int forecastCount(float width,int available,boolean daily){
        return Math.min(available,Math.max(3,Math.min(daily?7:6,(int)(width/(daily?52:43)))));
    }
    static String hourLabel(int hour,boolean clock24){
        if(clock24)return hour+":00";
        return (hour%12==0?12:hour%12)+(hour<12?"a":"p");
    }
    static boolean stale(long fetched,long now) {return fetched<=0 || now<fetched || now-fetched>90*60*1000L;}
    static int move(int current,int step,int count) {return count<2?0:(int)Math.floorMod((long)current+step,(long)count);}
    static int next(int current,int count) {return move(current,1,count);}
    static String temperature(double value) {return Double.isNaN(value)||Double.isInfinite(value)?"—°":Math.round(value)+"°";}
    static boolean coordinates(double lat,double lon) {return Double.isFinite(lat)&&Double.isFinite(lon)&&lat>=-90&&lat<=90&&lon>=-180&&lon<=180;}
}
