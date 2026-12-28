import dev.let.modified.ModifiedAction;
import java.time.Instant;
import java.time.ZoneId;

public class Tests {
    public static void main(String[] args) {
        long time = Instant.parse("2024-02-29T22:04:05.321Z").toEpochMilli();
        assert ModifiedAction.format(time, ZoneId.of("UTC")).equals("2024-02-29 22:04:05");
        assert ModifiedAction.format(time, ZoneId.of("+03:00")).equals("2024-03-01 01:04:05");
    }
}
