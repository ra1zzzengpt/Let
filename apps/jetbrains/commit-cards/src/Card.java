package dev.let.cards;

import dev.let.shared.Git;
import java.awt.*;
import java.awt.image.BufferedImage;

public final class Card {
    public record Stats(int files, long added, long removed) {}
    public static Stats stats(String numstat) {
        int files = 0;
        long added = 0, removed = 0;
        for (String line : numstat.split("\0")) {
            String[] fields = line.split("\t", 3);
            if (fields.length < 3) continue;
            files++;
            if (!fields[0].equals("-")) added += Long.parseLong(fields[0]);
            if (!fields[1].equals("-")) removed += Long.parseLong(fields[1]);
        }
        return new Stats(files, added, removed);
    }
    private static String fit(Graphics2D g, String value, int width) {
        if (g.getFontMetrics().stringWidth(value) <= width) return value;
        int i = 0;
        while (i < value.length() && g.getFontMetrics().stringWidth(value.substring(0, i) + "…") < width - 18)
            i = value.offsetByCodePoints(i, 1);
        return value.substring(0, i) + "…";
    }
    public static BufferedImage paint(String project, Git.Commit commit, Stats stats, boolean author) {
        var image = new BufferedImage(1200, 630, BufferedImage.TYPE_INT_RGB);
        Graphics2D g = image.createGraphics();
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
        g.setPaint(new GradientPaint(0, 0, new Color(0x444444), 1200, 630, new Color(0x111111)));
        g.fillRect(0, 0, 1200, 630);
        g.setColor(new Color(0x181818));
        g.fillRoundRect(32, 32, 1136, 566, 72, 72);
        g.setColor(new Color(0x303030));
        for (int i = 0; i < 10; i++) {
            g.rotate(Math.PI / 5, 1050, 155);
            g.fillRoundRect(1023, 60, 54, 95, 54, 54);
        }
        g.setColor(new Color(0xdcdcdc));
        g.fillOval(1035, 140, 30, 30);
        g.setFont(new Font(Font.SANS_SERIF, Font.BOLD, 29));
        g.drawString(fit(g, project, 810), 90, 115);
        g.setFont(new Font(Font.MONOSPACED, Font.PLAIN, 22));
        g.setColor(new Color(0xbcbcbc));
        g.drawString(commit.shortId() + "   /   " + commit.date(), 90, 159);
        g.setFont(new Font(Font.SANS_SERIF, Font.BOLD, 52));
        g.setColor(new Color(0xf4f4f4));
        String rest = commit.subject().strip();
        for (int i = 0; i < 3 && !rest.isEmpty(); i++) {
            int width = i == 0 ? 845 : 1010;
            int end = 0;
            while (end < rest.length()) {
                int next = rest.offsetByCodePoints(end, 1);
                if (g.getFontMetrics().stringWidth(rest.substring(0, next)) > width) break;
                end = next;
            }
            if (end < rest.length() && rest.lastIndexOf(' ', end) > 0) end = rest.lastIndexOf(' ', end);
            g.drawString(i == 2 ? fit(g, rest, width) : rest.substring(0, end), 88, 267 + 66 * i);
            rest = rest.substring(end).stripLeading();
        }
        g.setColor(new Color(0x383838));
        g.fillRoundRect(90, 454, 1020, 2, 2, 2);
        g.setFont(new Font(Font.SANS_SERIF, Font.PLAIN, 26));
        g.setColor(new Color(0xe4e4e4));
        g.drawString(author ? fit(g, commit.author(), 380) : "COMMIT", 90, 538);
        String summary = stats.files + " files     +" + stats.added + "     −" + stats.removed;
        g.setFont(new Font(Font.MONOSPACED, Font.BOLD, 25));
        int w = g.getFontMetrics().stringWidth(summary) + 52;
        g.fillRoundRect(1110 - w, 493, w, 68, 64, 64);
        g.setColor(new Color(0x181818));
        g.drawString(summary, 1136 - w, 536);
        g.dispose();
        return image;
    }
}
