package local.monochrome.widget;

import java.time.LocalDate;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DecimalStyle;
import java.util.Locale;

/** Face names double as persisted per-widget settings. */
enum ClockStyle {
    Scallop("Scallop"), Numeral("Circle"), Day("Circle"), Clover("Clover");

    final String shape;
    ClockStyle(String shape) { this.shape = shape; }

    static ClockStyle restore(String saved) {
        if ("Outline".equals(saved)) return Day;
        for (ClockStyle face : values()) if (face.name().equals(saved)) return face;
        return Scallop; // Minimal and newly added clocks
    }

    String label(LocalDate date, Locale locale) {
        if (this != Scallop && this != Day) return "";
        return DateTimeFormatter.ofPattern(this == Day ? "d" : "EEE d", locale)
                .withDecimalStyle(DecimalStyle.of(locale)).format(date);
    }

    static long nextMidnight(ZonedDateTime now) {
        return now.toLocalDate().plusDays(1).atStartOfDay(now.getZone()).toInstant().toEpochMilli();
    }
}
