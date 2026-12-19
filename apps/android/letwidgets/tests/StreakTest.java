package local.monochrome.widget;
import java.time.LocalDate;import java.util.TreeMap;
public class StreakTest {
 static int checks;static void check(boolean value){checks++;if(!value)throw new AssertionError("Streak check "+checks);}
 public static void main(String[] args){
  LocalDate today=LocalDate.of(2024,3,1);TreeMap<LocalDate,Integer> days=new TreeMap<>();
  check(Streak.count(days,today).days==-1);days.put(today,0);check(Streak.count(days,today).days==-1);
  days.put(today.minusDays(1),0);check(Streak.count(days,today).days==0);
  days.put(today.minusDays(1),2);days.put(today.minusDays(2),4);days.put(today.minusDays(3),0);
  check(Streak.count(days,today).days==2);check(!Streak.count(days,today).lowerBound);
  days.put(today,1);check(Streak.count(days,today).days==3); // includes leap day
  days.put(today.plusDays(1),4);check(Streak.count(days,today).days==3); // ignores future
  days.remove(today.minusDays(3));check(Streak.count(days,today).display().equals("3+"));
  days.remove(today.minusDays(1));check(Streak.count(days,today).display().equals("1+"));
  days.remove(today);check(Streak.count(days,today).display().equals("—")); // yesterday's cache not current
  days.clear();today=LocalDate.of(2026,1,1);days.put(today,1);days.put(today.minusDays(1),1);days.put(today.minusDays(2),0);
  check(Streak.count(days,today).days==2); // year boundary
  check(Streak.count(Contributions.decode("broken"),today).days==-1);
  LocalDate start=Contributions.start(today,26);check(java.time.temporal.ChronoUnit.DAYS.between(start,today)<=181);
  check(start.getDayOfWeek()==java.time.DayOfWeek.SUNDAY);
  System.out.println("StreakTest: "+checks+" checks passed (today grace, missing history, stale cache, leap/year boundaries, 26-week grid)");
 }
}