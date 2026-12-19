package local.monochrome.widget;

import java.time.LocalDate;
import java.util.Map;
import java.util.TreeMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Public profile calendar. Levels are GitHub's own buckets, not invented counts. */
final class Contributions {
    static final int WEEKS = 26;
    private static final Pattern CELL = Pattern.compile("<(?:td|rect)\\b[^>]*>", Pattern.CASE_INSENSITIVE);
    private static final Pattern ATTRIBUTE = Pattern.compile("\\b(data-date|data-level)\\s*=\\s*([\"'])(.*?)\\2", Pattern.CASE_INSENSITIVE);

    static TreeMap<LocalDate, Integer> parse(String html) {
        TreeMap<LocalDate, Integer> days = new TreeMap<>();
        Matcher cells = CELL.matcher(html);
        while (cells.find()) {
            String date = null, level = null;
            Matcher attributes = ATTRIBUTE.matcher(cells.group());
            while (attributes.find()) {
                if (attributes.group(1).equalsIgnoreCase("data-date")) date = attributes.group(3);
                else level = attributes.group(3);
            }
            if (date == null || level == null) continue;
            try {
                LocalDate day = LocalDate.parse(date);
                int value = Integer.parseInt(level);
                if (value < 0 || value > 4) throw new IllegalArgumentException("Invalid activity level");
                days.put(day, value);
            } catch (RuntimeException e) { throw new IllegalArgumentException("Invalid calendar cell", e); }
        }
        // Reject login/error pages and markup changes; callers retain the last valid cache.
        if (days.size() < 28) throw new IllegalArgumentException("GitHub calendar missing");
        return days;
    }

    static String encode(Map<LocalDate, Integer> days) {
        StringBuilder result = new StringBuilder();
        for (Map.Entry<LocalDate, Integer> day : days.entrySet())
            result.append(day.getKey()).append('=').append(day.getValue()).append('\n');
        return result.toString();
    }

    static TreeMap<LocalDate, Integer> decode(String value) {
        TreeMap<LocalDate, Integer> days = new TreeMap<>();
        if (value.isEmpty()) return days;
        try {
            for (String line : value.split("\n")) {
                String[] parts = line.split("=");
                int level = Integer.parseInt(parts[1]);
                if (parts.length != 2 || level < 0 || level > 4) return new TreeMap<>();
                days.put(LocalDate.parse(parts[0]), level);
            }
        } catch (RuntimeException e) { return new TreeMap<>(); }
        return days;
    }

    static LocalDate start(LocalDate today) {
        return start(today, WEEKS);
    }

    static LocalDate start(LocalDate today, int weeks) {
        if (weeks < 1) throw new IllegalArgumentException("weeks must be positive");
        return today.minusDays(today.getDayOfWeek().getValue() % 7).minusWeeks(weeks - 1);
    }
}
