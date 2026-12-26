package local.monochrome.widget;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.util.Locale;

public final class ClockStyleTest {
    private static void check(boolean ok) {
        if (!ok) throw new AssertionError();
    }

    public static void main(String[] args) {
        check(ClockStyle.restore("Minimal") == ClockStyle.Scallop);
        check(ClockStyle.restore("Outline") == ClockStyle.Day);
        check(ClockStyle.restore("unknown") == ClockStyle.Scallop);
        for (ClockStyle face : ClockStyle.values()) check(ClockStyle.restore(face.name()) == face);
        LocalDate date = LocalDate.of(2021, 10, 12);
        check(ClockStyle.Scallop.label(date, Locale.US).equals("Tue 12"));
        check(ClockStyle.Scallop.label(date, Locale.forLanguageTag("ru-RU")).endsWith(" 12"));
        check(ClockStyle.Day.label(date, Locale.US).equals("12"));
        check(ClockStyle.Day.label(date.plusMonths(1).withDayOfMonth(1), Locale.US).equals("1"));
        check(ClockStyle.Clover.label(date, Locale.US).isEmpty());
        check(ClockStyle.Numeral.label(date, Locale.US).isEmpty());
        for (String day : new String[]{"2024-02-28", "2024-03-10", "2024-11-03", "2024-12-31"}) {
            ZoneId zone = ZoneId.of("America/New_York");
            ZonedDateTime time = LocalDate.parse(day).atStartOfDay(zone).plusMinutes(1);
            ZonedDateTime next = Instant.ofEpochMilli(ClockStyle.nextMidnight(time)).atZone(zone);
            check(next.toLocalDate().equals(time.toLocalDate().plusDays(1)));
            check(next.toLocalTime().toSecondOfDay() == 0);
        }
        System.out.println("ClockStyleTest: presets, migration, localized day, leap day, DST and New Year passed");
    }
}
