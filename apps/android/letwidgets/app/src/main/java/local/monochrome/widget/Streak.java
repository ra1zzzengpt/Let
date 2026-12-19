package local.monochrome.widget;

import java.time.LocalDate;
import java.util.Map;

/** Counts contribution days, not commits. Missing history is never treated as zero. */
final class Streak {
    static final class Result {
        final int days;
        final boolean lowerBound;
        Result(int days, boolean lowerBound) { this.days=days; this.lowerBound=lowerBound; }
        String display() { return days<0 ? "—" : Integer.toString(days)+(lowerBound?"+":""); }
    }
    static Result count(Map<LocalDate,Integer> calendar, LocalDate today) {
        Integer current=calendar.get(today);
        if(current==null) return new Result(-1,false);
        LocalDate day=current>0?today:today.minusDays(1);
        int count=0;
        while(true) {
            Integer level=calendar.get(day);
            if(level==null) return count==0?new Result(-1,false):new Result(count,true);
            if(level==0) return new Result(count,false);
            count++; day=day.minusDays(1);
        }
    }
}
