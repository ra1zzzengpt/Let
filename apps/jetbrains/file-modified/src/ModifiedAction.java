package dev.let.modified;

import com.intellij.openapi.actionSystem.ActionUpdateThread;
import com.intellij.openapi.actionSystem.AnActionEvent;
import com.intellij.openapi.actionSystem.CommonDataKeys;
import com.intellij.openapi.ide.CopyPasteManager;
import com.intellij.openapi.project.DumbAwareAction;
import com.intellij.openapi.util.Key;
import com.intellij.openapi.vfs.VirtualFile;
import java.awt.datatransfer.StringSelection;
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import org.jetbrains.annotations.NotNull;

public final class ModifiedAction extends DumbAwareAction {
    private static final Key<String> TIMESTAMP = Key.create("Let.FileModified.timestamp");
    private static final DateTimeFormatter FORMAT = DateTimeFormatter.ofPattern("uuuu-MM-dd HH:mm:ss", Locale.ROOT);

    @Override public @NotNull ActionUpdateThread getActionUpdateThread() { return ActionUpdateThread.BGT; }

    public static String format(long millis, ZoneId zone) {
        return FORMAT.format(Instant.ofEpochMilli(millis).atZone(zone));
    }

    @Override public void update(@NotNull AnActionEvent event) {
        VirtualFile[] selection = event.getData(CommonDataKeys.VIRTUAL_FILE_ARRAY);
        VirtualFile file = selection == null ? event.getData(CommonDataKeys.VIRTUAL_FILE)
                : selection.length == 1 ? selection[0] : null;
        var presentation = event.getPresentation();
        boolean visible = file != null && file.isValid() && file.isInLocalFileSystem() && !file.isDirectory();
        presentation.setEnabledAndVisible(visible);
        if (!visible) return;

        // Read VFS metadata, not the editor document's modification counter or Git history.
        String time = format(file.getTimeStamp(), ZoneId.systemDefault());
        presentation.setText("Modified: " + time);
        presentation.putClientProperty(TIMESTAMP, time);
    }

    @Override public void actionPerformed(@NotNull AnActionEvent event) {
        String time = event.getPresentation().getClientProperty(TIMESTAMP);
        if (time != null) CopyPasteManager.getInstance().setContents(new StringSelection(time));
    }
}
