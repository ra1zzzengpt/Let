package dev.let.icons;

import com.intellij.ide.FileIconPatcher;
import com.intellij.ide.projectView.PresentationData;
import com.intellij.ide.projectView.ProjectViewNode;
import com.intellij.ide.projectView.ProjectViewNodeDecorator;
import com.intellij.openapi.project.Project;
import com.intellij.openapi.vfs.VirtualFile;
import com.intellij.openapi.util.IconLoader;
import java.awt.image.RGBImageFilter;
import javax.swing.Icon;

/** Let the IDE resolve the icon first, including language and source-root variants. */
public final class LetIcons implements FileIconPatcher, ProjectViewNodeDecorator {
    static final class Monochrome extends RGBImageFilter {
        @Override public int filterRGB(int x, int y, int argb) {
            int red = (argb >>> 16) & 255, green = (argb >>> 8) & 255, blue = argb & 255;
            // Rec. 709 weights. Existing neutral pixels are unchanged, even on a second pass.
            int gray = (2126 * red + 7152 * green + 722 * blue + 5000) / 10000;
            return (argb & 0xff000000) | gray * 0x010101;
        }
    }

    static Icon monochrome(Icon original) {
        return IconLoader.INSTANCE.filterIcon(original, Monochrome::new);
    }

    @Override public Icon patchIcon(Icon icon, VirtualFile file, int flags, Project project) {
        return file.isInLocalFileSystem() ? monochrome(icon) : icon;
    }

    @Override public void decorate(ProjectViewNode<?> node, PresentationData data) {
        // Project view can supply its own icon instead of going through FileIconPatcher.
        VirtualFile file = node.getVirtualFile();
        Icon original = data.getIcon(false);
        if (file != null && file.isInLocalFileSystem() && original != null) {
            data.setIcon(monochrome(original));
        }
    }
}
