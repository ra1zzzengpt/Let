package dev.let.icons;

import com.intellij.ide.FileIconProvider;
import com.intellij.ide.IconProvider;
import com.intellij.openapi.project.DumbAware;
import com.intellij.openapi.project.Project;
import com.intellij.openapi.util.IconLoader;
import com.intellij.openapi.vfs.VirtualFile;
import com.intellij.psi.PsiElement;
import com.intellij.psi.PsiFileSystemItem;
import java.util.Locale;
import javax.swing.Icon;

public final class LetIcons extends IconProvider implements FileIconProvider, DumbAware {
    public static String glyph(String name, boolean folder) {
        String n = name.toLowerCase(Locale.ROOT);
        if (folder) return switch (n) {
            case "src", "source", "lib", "include" -> "folder-code";
            case "tests", "test", "spec" -> "folder-test";
            case "dist", "build", "target", "out" -> "folder-build";
            case "assets", "resources", "res", "images" -> "folder-assets";
            case ".git", ".github", ".gitlab" -> "folder-git";
            default -> "folder";
        };
        if (n.startsWith("dockerfile") || n.startsWith("compose.")) return "container";
        if (n.startsWith("license") || n.startsWith("copying")) return "license";
        if (n.startsWith(".git")) return "branch";
        if (n.startsWith(".env")) return "lock";
        if (n.equals("makefile") || n.equals("cmakelists.txt") || n.endsWith(".gradle.kts")) return "build";
        return switch (n.substring(n.lastIndexOf('.') + 1)) {
            case "cpp", "cc", "cxx", "hpp" -> "cpp";
            case "h", "c" -> "c";
            case "rs" -> "rust";
            case "kt", "kts" -> "kotlin";
            case "java", "class" -> "java";
            case "py", "pyi", "pyw" -> "python";
            case "js", "jsx", "mjs", "cjs" -> "js";
            case "ts", "tsx" -> "ts";
            case "css", "scss", "less" -> "style";
            case "xml", "html", "htm", "vue", "svelte" -> "markup";
            case "json", "jsonc", "json5" -> "braces";
            case "toml", "ini", "yaml", "yml", "conf", "properties" -> "settings";
            case "sql", "sqlite", "db" -> "database";
            case "jpg", "png", "gif", "webp", "jpeg", "svg", "ico" -> "image";
            case "wav", "mp3", "flac", "ogg" -> "music";
            case "mp4", "webm", "mov", "mkv" -> "movie";
            case "sh", "bash", "zsh", "fish", "bat", "ps1" -> "terminal";
            case "jar", "tgz", "gz", "zip", "tar", "rar", "7z" -> "archive";
            case "md", "mdx", "rst" -> "markdown";
            case "lock" -> "lock";
            case "gradle", "cmake" -> "build";
            case "go", "rb", "lua", "swift", "php", "dart", "cs", "zig" -> "code";
            default -> "file";
        };
    }

    @Override public Icon getIcon(VirtualFile file, int flags, Project project) {
        if (!file.isInLocalFileSystem()) return null;
        return IconLoader.getIcon("/icons/" + glyph(file.getName(), file.isDirectory()) + ".svg", LetIcons.class);
    }

    @Override public Icon getIcon(PsiElement element, int flags) {
        if (!(element instanceof PsiFileSystemItem item)) return null;
        VirtualFile file = item.getVirtualFile();
        return file == null ? null : getIcon(file, flags, element.getProject());
    }
}
