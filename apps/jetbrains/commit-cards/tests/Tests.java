import dev.let.cards.Card;
import dev.let.shared.Git;
public class Tests {
    public static void main(String[] args) {
        var stats = Card.stats("7\t2\ttext\0-\t-\timage\0");
        assert stats.equals(new Card.Stats(2,7,2));
        var commit = new Git.Commit("abcdef1234", "2026-01-01", "Tester", "Пример change ".repeat(40));
        var image = Card.paint("Let", commit, stats, false);
        assert image.getWidth() == 1200 && image.getHeight() == 630;
        assert image.getRGB(15,15) != image.getRGB(60,60);
    }
}
