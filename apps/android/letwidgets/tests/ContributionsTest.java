package local.monochrome.widget;

import java.time.LocalDate;
import java.util.TreeMap;

/** Fixture tests; these do not claim to verify the live GitHub response. */
public class ContributionsTest {
    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }
    static void rejects(String html) {
        try { Contributions.parse(html); }
        catch (IllegalArgumentException expected) { return; }
        throw new AssertionError("Accepted invalid calendar");
    }
    public static void main(String[] args) {
        LocalDate first = LocalDate.of(2024, 2, 15);
        StringBuilder html = new StringBuilder("<table>");
        // GitHub lays cells out by weekday, not chronological order. Include leap day.
        for (int row=0; row<7; row++) for (int week=0; week<5; week++) {
            int i = week*7+row;
            html.append("<td class='ContributionCalendar-day' data-level = '")
                .append(i%5).append("'\n data-date=\"").append(first.plusDays(i)).append("\"></td>");
        }
        html.append("<td class='legend'></td></table>");
        TreeMap<LocalDate, Integer> days = Contributions.parse(html.toString());
        check(days.size()==35, "35 distinct dates expected");
        for (int i=0; i<35; i++) check(days.get(first.plusDays(i))==i%5, "Date/level mismatch");
        check(days.equals(Contributions.decode(Contributions.encode(days))), "Cache round trip");
        check(Contributions.parse(html.toString().replace("td", "rect")).equals(days), "SVG cells supported");
        rejects("<html>Sign in to GitHub</html>");
        rejects(html.toString().replace("data-level = '4'", "data-level='9'"));
        rejects(html.toString().replace("2024-02-29", "2024-02-30"));
        check(Contributions.decode("corrupt cache").isEmpty(), "Corrupt cache ignored");
        LocalDate sunday = LocalDate.of(2026, 11, 29);
        check(Contributions.start(sunday).equals(sunday.minusWeeks(25)), "Sunday begins final column");
        check(Contributions.start(sunday.plusDays(6)).equals(Contributions.start(sunday)), "Saturday stays in column");
        check(Contributions.start(sunday.plusDays(7)).equals(Contributions.start(sunday).plusWeeks(1)), "Next week advances grid");
        check(Contributions.start(sunday, 13).equals(sunday.minusWeeks(12)), "Mini calendar is 13 weeks");
        check(Contributions.start(sunday.plusDays(6), 13).equals(sunday.minusWeeks(12)), "Mini calendar stays aligned");
        System.out.println("PASS: HTML fixtures, date/level mapping, leap day, cache, invalid responses, week boundaries");
    }
}
