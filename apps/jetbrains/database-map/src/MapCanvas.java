package dev.let.dbmap;

import javax.swing.*;
import java.awt.*;
import java.awt.event.*;
import java.util.function.Consumer;
import static dev.let.dbmap.Diagram.*;

final class MapCanvas extends JPanel {
    private final Consumer<String> status;
    private final Consumer<Schema.Id> focus;
    private MapPainter painter = new MapPainter(false);
    private Diagram map;
    private String message = "Reading database model…";
    private Card selected, hover;
    private int row = -1;
    private double zoom = 1, dx, dy;
    private boolean autoFit = true;

    MapCanvas(Consumer<String> status, Consumer<Schema.Id> focus) {
        this.status = status; this.focus = focus;
        setPreferredSize(new Dimension(1080, 620));
        addComponentListener(new ComponentAdapter() {
            @Override public void componentResized(ComponentEvent e) { if (autoFit) fit(); }
        });
        var mouse = new MouseAdapter() {
            private Point start, last;
            private Card held;
            private boolean dragging;
            private Card hit(MouseEvent e) {
                return map == null ? null : map.hit((e.getX()-dx)/zoom, (e.getY()-dy)/zoom);
            }
            @Override public void mouseMoved(MouseEvent e) {
                var card = hit(e);
                int index = card == null || zoom < .40 ? -1 : card.row((e.getY()-dy)/zoom);
                if (card != hover || row != index) {
                    hover = card; row = index;
                    setCursor(Cursor.getPredefinedCursor(card == null ? Cursor.DEFAULT_CURSOR : Cursor.HAND_CURSOR));
                    info();
                }
            }
            @Override public void mouseExited(MouseEvent e) { hover = null; row = -1; info(); }
            @Override public void mousePressed(MouseEvent e) {
                held = SwingUtilities.isLeftMouseButton(e) ? hit(e) : null;
                start = last = e.getPoint(); dragging = false;
            }
            @Override public void mouseDragged(MouseEvent e) {
                if (start == null || !dragging && start.distance(e.getPoint()) < 4) return;
                dragging = true; autoFit = false;
                int x = e.getX()-last.x, y = e.getY()-last.y;
                if (held == null) { dx += x; dy += y; }
                else map.move(held, x / zoom, y / zoom);
                last = e.getPoint(); repaint();
            }
            @Override public void mouseReleased(MouseEvent e) {
                if (!dragging && SwingUtilities.isLeftMouseButton(e)) {
                    selected = held;
                    if (held != null && e.getClickCount() == 2) focus.accept(held.table.id());
                    info();
                }
                held = null; start = null;
            }
            @Override public void mouseWheelMoved(MouseWheelEvent e) {
                zoomAt(e.getX(), e.getY(), Math.pow(1.15, -e.getPreciseWheelRotation()));
                mouseMoved(e);
            }
        };
        addMouseListener(mouse); addMouseMotionListener(mouse); addMouseWheelListener(mouse);
    }

    void display(Diagram diagram, String message) {
        this.map = diagram; this.message = message;
        selected = hover = null; row = -1;
        info(); fit();
    }
    void light(boolean light) { painter = new MapPainter(light); repaint(); }
    void reset() { if (map != null) map.arrange(); selected = hover = null; row = -1; info(); fit(); }
    void fit() {
        autoFit = true;
        if (map != null && getWidth() > 0 && getHeight() > 0) {
            var box = map.bounds();
            zoom = Math.min(1.4, Math.min(getWidth()/box.width, getHeight()/box.height));
            dx = getWidth() / 2.0 - box.getCenterX()*zoom;
            dy = getHeight() / 2.0 - box.getCenterY()*zoom;
        }
        repaint();
    }
    void zoomAt(double x, double y, double factor) {
        if (map == null) return;
        autoFit = false;
        double next = Math.clamp(zoom * factor, Math.min(zoom, .02), 4.0);
        dx = x - (x-dx)*next/zoom; dy = y - (y-dy)*next/zoom;
        zoom = next; repaint();
    }
    private void info() {
        var card = hover != null ? hover : selected;
        String text = "Drag tables or background   ·   Scroll to zoom   ·   Double-click for neighbours";
        if (card != null) {
            text = card.table.id().toString();
            if (row >= 0 && hover != null) {
                var field = card.table.columns().get(row);
                text += "." + field.name() + "   ·   " + field.type() + (field.required() ? "   ·   NOT NULL" : "");
            }
        }
        status.accept(text); repaint();
    }

    @Override protected void paintComponent(Graphics graphics) {
        super.paintComponent(graphics);
        var g = (Graphics2D)graphics.create();
        try {
            painter.background(g, getWidth(), getHeight(), dx, dy, zoom);
            if (map == null || map.cards.isEmpty()) {
                g.setFont(getFont().deriveFont(Font.BOLD, 15f)); g.setColor(Color.GRAY);
                g.drawString(message, Math.max(12, (getWidth()-g.getFontMetrics().stringWidth(message))/2), getHeight()/2);
            } else {
                g.translate(dx, dy); g.scale(zoom, zoom);
                painter.draw(g, map, hover == null ? selected : hover, row, zoom, false);
            }
        } finally { g.dispose(); }
    }
}
