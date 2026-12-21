package dev.let.map;

import dev.let.shared.Sources.File;
import java.util.*;

public final class NetworkChecks {
    public static void run() {
        var files = List.of(new File("a.md", "book/a.md", "Read [[b#section|part]]"),
                new File("b.md", "book/b.md", "[[c]]"), new File("c.md", "c.md", "end"),
                new File("b.md", "other/b.md", "elsewhere"));
        var graph = new Atlas("Links", files, () -> {});
        assert graph.links.size() == 2;
        assert graph.neighbours(0,1).equals(BitSet.valueOf(new long[]{3}));
        assert graph.neighbours(0,2).equals(BitSet.valueOf(new long[]{7}));
        var net = new Network(graph);
        graph.layout.visible.and(graph.neighbours(0,1));
        net.arrange(0);
        assert net.hit(600,380,1)==0;
        graph.layout.move(0,5000,-5000); graph.layout.step(0);
        assert graph.layout.x[0]==1180 && graph.layout.y[0]==20;
        assert net.image().getWidth()==2400;
        var chain = new ArrayList<File>();
        for (int i=0;i<Atlas.LIMIT;i++) chain.add(new File("n"+i+".py","n"+i+".py","import n"+(i+1)));
        var dense = new Atlas("6000",chain,()->{});
        assert dense.links.size()==Atlas.LIMIT-1 && dense.neighbours(5000,3).cardinality()==7;
        for (double x : dense.layout.x) assert Double.isFinite(x) && x>=20 && x<=1180;
    }
}
