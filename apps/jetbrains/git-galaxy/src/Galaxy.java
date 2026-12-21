package dev.let.galaxy;

import dev.let.shared.Git;
import java.io.IOException;
import java.nio.file.Path;
import java.util.*;

public final class Galaxy {
    public record Star(String id, List<String> parents, String date, String author, String refs, String title,
                       double x, double y) {
        public String shortId() { return id.substring(0,8); }
        public boolean matches(String q) {
            return q.isEmpty() || (id+" "+date+" "+author+" "+refs+" "+title).toLowerCase(Locale.ROOT).contains(q);
        }
        public boolean merge() { return parents.size() > 1; }
    }
    public record Edge(int child, int parent, boolean merge) {}
    public final List<Star> stars = new ArrayList<>();
    public final List<Edge> edges = new ArrayList<>();

    public static Galaxy load(Path root) throws IOException, InterruptedException {
        return new Galaxy(Git.read(root, "log", "--topo-order", "--decorate=short", "-500", "-z",
                "--format=%H%x00%P%x00%as%x00%an%x00%D%x00%s", "--branches", "--remotes", "--tags", "HEAD", "--"));
    }
    public Galaxy(String data) throws IOException {
        String[] parts = data.split("\0",-1);
        int n = parts.length/6;
        if (n == 0) throw new IOException("No commits here yet.");
        var ids = new HashMap<String,Integer>();
        // Archimedean arms: the newest tips are near the core; arc distance stays nearly constant.
        for (int i=0; i<n; i++) {
            int k = i*6;
            if (!parts[k].matches("[0-9a-f]{40,64}")) throw new IOException("Invalid Git log record.");
            double t = Math.sqrt(i), a = t * 3.4, r = t / Math.sqrt(n);
            List<String> parents = parts[k+1].isEmpty() ? List.of() : List.of(parts[k+1].split(" "));
            ids.put(parts[k], i);
            stars.add(new Star(parts[k], parents, parts[k+2], parts[k+3], parts[k+4], parts[k+5],
                    500+425*r*Math.cos(a), 315+280*r*Math.sin(a)));
        }
        for (int i=0; i<n; i++) {
            var parents = stars.get(i).parents;
            for (int j=0; j<parents.size(); j++) {
                Integer parent = ids.get(parents.get(j));
                if (parent != null) edges.add(new Edge(i,parent,j>0));
            }
        }
    }
}
