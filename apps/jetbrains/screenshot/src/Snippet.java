package dev.let.screenshot;

import java.awt.*;
import java.awt.image.BufferedImage;
import java.util.List;

public final class Snippet {
    public record Span(int start, int end, Color color) {}
    public static BufferedImage paint(String text, String title, String font, Color bg, Color fg, List<Span> spans, int tab) {
        String[] lines = text.split("\n");
        if (text.isBlank() || lines.length > 100) throw new IllegalArgumentException("Select 1–100 lines containing code.");
        var face = new Font(font, Font.PLAIN, 22);
        var measure = new BufferedImage(1, 1, BufferedImage.TYPE_INT_RGB).createGraphics();
        var metrics = measure.getFontMetrics(face);
        String spaces = " ".repeat(Math.max(1, Math.min(tab, 16)));
        int width = 480;
        for (String line : lines) width = Math.max(width, metrics.stringWidth(line.replace("\t", spaces)) + 130);
        int step = metrics.getHeight() + 5, height = 152 + step * lines.length;
        measure.dispose();
        if (width > 4096 || (long) width * height > 12000000)
            throw new IllegalArgumentException("Image too large. Select a smaller block.");
        BufferedImage result = new BufferedImage(width, height, BufferedImage.TYPE_INT_RGB);
        Graphics2D g = result.createGraphics();
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
        g.setPaint(new GradientPaint(0, 0, new Color(0x929292), width, height, new Color(0x282828)));
        g.fillRect(0, 0, width, height);
        g.setColor(new Color(0, 0, 0, 60));
        g.fillRoundRect(32, 42, width - 64, height - 64, 32, 32);
        g.setColor(bg);
        g.fillRoundRect(32, 32, width - 64, height - 64, 32, 32);
        g.setColor(fg);
        for (int i = 0; i < 3; i++) g.fillOval(60 + i * 18, 58, 9, 9);
        g.setFont(face.deriveFont(16f));
        g.clipRect(55, 45, width - 110, height - 85);
        g.drawString(title, 130, 69);
        g.setFont(face);
        int offset = 0, index = 0, y = 110;
        for (String line : lines) {
            int x = 64, limit = offset + line.length();
            while (offset < limit) {
                while (index < spans.size() && spans.get(index).end <= offset) index++;
                Span span = index < spans.size() ? spans.get(index) : null;
                boolean colored = span != null && span.start <= offset;
                int next = span == null ? limit : Math.min(limit, colored ? span.end : span.start);
                String part = text.substring(offset, next).replace("\t", spaces);
                g.setColor(colored ? span.color : fg);
                g.drawString(part, x, y);
                x += metrics.stringWidth(part);
                offset = next;
            }
            offset++;
            y += step;
        }
        g.dispose();
        return result;
    }
}
