package dev.let.map;

import java.awt.*;
import java.awt.geom.*;
import java.awt.image.BufferedImage;
import java.util.BitSet;

final class Network {
    private final Atlas atlas;
    private final Forces layout;
    private final double[] originalX, originalY;
    Network(Atlas atlas) {
        this.atlas=atlas; layout=atlas.layout;
        originalX=layout.x.clone(); originalY=layout.y.clone();
    }
    void restore() {
        System.arraycopy(originalX,0,layout.x,0,originalX.length);
        System.arraycopy(originalY,0,layout.y,0,originalY.length);
    }
    void arrange(int focus) {
        // Spread the selected subgraph in the whole viewport, even for an isolated file.
        int rank=1, n=layout.visible.cardinality();
        for (int i=layout.visible.nextSetBit(0);i>=0;i=layout.visible.nextSetBit(i+1)) {
            int k = i==focus ? 0 : rank++;
            double a=2.39996323*k, r=Math.sqrt((double)k/n);
            layout.x[i]=600+470*r*Math.cos(a); layout.y[i]=380+295*r*Math.sin(a);
        }
    }
    private double radius(int i) {
        return Math.min(12,2.1+Math.sqrt(atlas.adjacent.get(i).size())+Math.log1p(atlas.dots.get(i).lines())*.23);
    }
    int hit(double x, double y, double scale) {
        int nearest=-1; double best=Double.MAX_VALUE;
        for (int i=layout.visible.nextSetBit(0);i>=0;i=layout.visible.nextSetBit(i+1)) {
            double d=Point2D.distance(x,y,layout.x[i],layout.y[i]);
            if (d<best && d<radius(i)+4/scale) { best=d; nearest=i; }
        }
        return nearest;
    }
    void draw(Graphics2D g, int focus, double scale) {
        g.setColor(new Color(0x111219)); g.fillRect(0,0,Atlas.WIDTH,Atlas.HEIGHT);
        BitSet nodes=layout.visible;
        int n=nodes.cardinality();
        var labels = new java.util.ArrayList<Rectangle2D>();
        g.setStroke(new BasicStroke((float)(1/scale)));
        g.setColor(new Color(177,185,235,focus>=0?22:n>1000?45:85));
        for (var edge: atlas.links) {
            int i=edge.a(), j=edge.b();
            if (!nodes.get(i) || !nodes.get(j)) continue;
            g.draw(new Line2D.Double(layout.x[i],layout.y[i],layout.x[j],layout.y[j]));
        }
        if (focus>=0) {
            g.setColor(new Color(0xd0d5f7));
            for (int j:atlas.adjacent.get(focus)) if (nodes.get(j))
                g.draw(new Line2D.Double(layout.x[focus],layout.y[focus],layout.x[j],layout.y[j]));
        }
        g.setFont(new Font("SansSerif",Font.PLAIN,14).deriveFont((float)(13/scale)));
        var clip=g.getClipBounds();
        for (int i=nodes.nextSetBit(0);i>=0;i=nodes.nextSetBit(i+1)) {
            var dot=atlas.dots.get(i);
            double x=layout.x[i], y=layout.y[i], r=radius(i);
            if (clip!=null && !clip.intersects(x-r-2,y-r-2,2*r+4,2*r+4)) continue;
            boolean dim=focus>=0 && i!=focus && !atlas.adjacent.get(focus).contains(i);
            g.setColor(new Color(dim ? 0x464855 : Atlas.INK[dot.group()]));
            g.fill(new Ellipse2D.Double(x-r,y-r,2*r,2*r));
            if (i==focus) g.draw(new Ellipse2D.Double(x-r-4,y-r-4,2*r+8,2*r+8));
            if (!dim && i!=focus && (n<25 || scale>3.5 || scale>1.3 && atlas.adjacent.get(i).size()>=6)) {
                var bounds = g.getFontMetrics().getStringBounds(dot.name(),g);
                var box = new Rectangle2D.Double(x+r+2,y-3+bounds.getY(),bounds.getWidth(),bounds.getHeight());
                if (labels.stream().noneMatch(box::intersects)) {
                    labels.add(box); g.drawString(dot.name(),(float)box.x,(float)(y-3));
                }
            }
        }
        if (focus>=0 && nodes.get(focus)) {
            var name = atlas.dots.get(focus).name();
            var metrics = g.getFontMetrics();
            float x=(float)(layout.x[focus]+radius(focus)+5/scale), y=(float)layout.y[focus];
            if (x + metrics.stringWidth(name)>Atlas.WIDTH) x=(float)(layout.x[focus]-radius(focus)-5/scale-metrics.stringWidth(name));
            g.setColor(new Color(0x111219));
            g.fill(new Rectangle2D.Double(x,y-metrics.getAscent(),metrics.stringWidth(name),metrics.getHeight()));
            g.setColor(Color.WHITE); g.drawString(name,x,y);
        }
    }
    BufferedImage image() {
        var image=new BufferedImage(Atlas.WIDTH*2,Atlas.HEIGHT*2,BufferedImage.TYPE_INT_RGB);
        var g=image.createGraphics();
        try {
            g.setRenderingHint(RenderingHints.KEY_ANTIALIASING,RenderingHints.VALUE_ANTIALIAS_ON);
            g.scale(2,2); draw(g,-1,1);
        } finally { g.dispose(); }
        return image;
    }
}
