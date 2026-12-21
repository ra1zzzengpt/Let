package dev.let.shared;

import java.awt.*;
import java.awt.event.*;
import javax.swing.*;

/** Common graph camera. Model coordinates are independent of window size and scaling. */
public abstract class GraphCanvas extends JPanel {
    private double zoom = 1, panX, panY;
    private final int width, height;
    public GraphCanvas(int width, int height) {
        this.width = width; this.height = height;
        setPreferredSize(new Dimension(900, 570)); setBackground(new Color(0x111219));
        var mouse = new MouseAdapter() {
            private Point start, last;
            private int node;
            private boolean dragging;
            private int hit(MouseEvent e) { return pick((e.getX()-x())/scale(), (e.getY()-y())/scale()); }
            @Override public void mousePressed(MouseEvent e) {
                start = last = e.getPoint(); node = hit(e); dragging = false;
            }
            @Override public void mouseDragged(MouseEvent e) {
                if (start == null || !dragging && start.distance(e.getPoint()) < 4) return;
                dragging = true;
                double dx = e.getX()-last.x, dy = e.getY()-last.y;
                if (node < 0 || !moveNode(node, dx/scale(), dy/scale())) { panX += dx; panY += dy; }
                last = e.getPoint(); repaint();
            }
            @Override public void mouseReleased(MouseEvent e) {
                if (start != null && !dragging && node >= 0 && node == hit(e)) select(node,e);
                start = null;
            }
            @Override public void mouseWheelMoved(MouseWheelEvent e) {
                double old = scale(), mx = (e.getX()-x())/old, my = (e.getY()-y())/old;
                zoom = Math.clamp(zoom*Math.pow(1.15,-e.getPreciseWheelRotation()), .3, 32);
                panX += e.getX()-x()-mx*scale(); panY += e.getY()-y()-my*scale(); repaint();
            }
            @Override public void mouseMoved(MouseEvent e) { hover(hit(e)); }
            @Override public void mouseExited(MouseEvent e) { hover(-1); }
        };
        addMouseListener(mouse); addMouseMotionListener(mouse); addMouseWheelListener(mouse);
    }
    public void reset() { zoom = 1; panX = panY = 0; hover(-1); repaint(); }
    protected double scale() { return zoom * Math.min(getWidth()/(double)width, getHeight()/(double)height); }
    private double x() { return panX+(getWidth()-width*scale())/2; }
    private double y() { return panY+(getHeight()-height*scale())/2; }
    protected abstract void draw(Graphics2D g);
    protected abstract int pick(double x, double y);
    protected abstract void select(int node, MouseEvent e);
    protected abstract void hover(int node);
    protected boolean moveNode(int node, double dx, double dy) { return false; }
    @Override protected void paintComponent(Graphics graphics) {
        super.paintComponent(graphics);
        var g = (Graphics2D)graphics.create();
        try {
            g.translate(x(),y()); g.scale(scale(),scale());
            g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
            draw(g);
        } finally { g.dispose(); }
    }
}
