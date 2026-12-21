package dev.let.map;

import java.util.*;

/** Local repulsion uses spatial bins; springs iterate only actual edges. */
final class Forces {
    private static final int COLS=61, ROWS=39, CELL=20;
    private final Atlas atlas;
    private final int[] heads = new int[COLS*ROWS], next;
    private final double[] dx, dy;
    final double[] x, y;
    final BitSet visible;
    Forces(Atlas atlas) {
        this.atlas = atlas;
        int n = atlas.dots.size();
        next = new int[n]; dx = new double[n]; dy = new double[n];
        x = new double[n]; y = new double[n]; visible = new BitSet(n);
        reset();
    }
    void reset() {
        visible.set(0,x.length);
        for (int i=0;i<x.length;i++) { x[i]=atlas.dots.get(i).x(); y[i]=atlas.dots.get(i).y(); }
    }
    void move(int i, double deltaX, double deltaY) {
        x[i]=Math.clamp(x[i]+deltaX, 20, 1180); y[i]=Math.clamp(y[i]+deltaY, 20, 740);
    }
    void step(int held) {
        Arrays.fill(heads,-1); Arrays.fill(dx,0); Arrays.fill(dy,0);
        for (int i=visible.nextSetBit(0); i>=0; i=visible.nextSetBit(i+1)) {
            int col=(int)x[i]/CELL, row=(int)y[i]/CELL;
            for (int r=row-1;r<=row+1;r++) for (int c=col-1;c<=col+1;c++) {
                for (int j=heads[r*COLS+c];j>=0;j=next[j]) {
                    double u=x[i]-x[j], v=y[i]-y[j];
                    double distance = Math.sqrt(u*u+v*v);
                    if (distance>=CELL) continue;
                    if (distance<.001) { u=1; distance=1; }
                    double force=(CELL-distance)*.105/distance;
                    dx[i]+=force*u; dy[i]+=force*v; dx[j]-=force*u; dy[j]-=force*v;
                }
            }
            next[i]=heads[row*COLS+col]; heads[row*COLS+col]=i;
        }
        for (var edge: atlas.links) {
            int i=edge.a(), j=edge.b();
            if (!visible.get(i) || !visible.get(j)) continue;
            double u=x[j]-x[i], v=y[j]-y[i];
            double force=.046*(1-38/Math.max(1,Math.sqrt(u*u+v*v)));
            dx[i]+=force*u; dy[i]+=force*v; dx[j]-=force*u; dy[j]-=force*v;
        }
        for (int i=visible.nextSetBit(0); i>=0; i=visible.nextSetBit(i+1)) {
            if (i==held) continue;
            double damp=Math.sqrt(1+atlas.adjacent.get(i).size());
            move(i,Math.clamp(dx[i]/damp,-8,8),Math.clamp(dy[i]/damp,-8,8));
        }
    }
}
