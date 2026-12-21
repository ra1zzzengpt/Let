import java.nio.file.Path;
import dev.let.ports.Listeners;
public class Tests {
    public static void main(String[] args) {
        var rows = Listeners.parse("""
                tcp LISTEN 0 64 [::1]:9090 [::]:* users:(("java",pid=7,fd=5),("java",pid=7,fd=6),("test",pid=8,fd=5))
                udp UNCONN 0 0 0.0.0.0:53 0.0.0.0:*
                broken input
                """, p -> p.equals("7") ? "/repo/app" : "/repo2");
        assert rows.size() == 3 && rows.getFirst().port() == 53;
        assert rows.get(1).address().equals("[::1]") && rows.get(1).pid().equals("7");
        assert rows.get(1).inProject(Path.of("/repo")) && !rows.getLast().inProject(Path.of("/repo"));
    }
}
