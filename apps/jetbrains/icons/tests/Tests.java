import dev.let.icons.LetIcons;
public class Tests {
    public static void main(String[] args) {
        assert LetIcons.glyph("MAIN.CPP", false).equals("cpp");
        assert LetIcons.glyph("main.rs", false).equals("rust");
        assert LetIcons.glyph("src", true).equals("folder-code");
        assert LetIcons.glyph("a.b", true).equals("folder");
        assert LetIcons.glyph("CMakeLists.txt", false).equals("build");
        assert LetIcons.glyph(".env.prod", false).equals("lock");
    }
}
