import dev.let.codepet.EventsTest;
import dev.let.codepet.PetTest;
import javax.swing.SwingUtilities;

public class Tests {
    public static void main(String[] args) throws Exception {
        EventsTest.run();
        SwingUtilities.invokeAndWait(PetTest::run);
    }
}
