package dev.let.replay;

import com.intellij.openapi.actionSystem.*;
import com.intellij.openapi.project.DumbAwareAction;
import com.intellij.openapi.ui.Messages;
import java.util.List;

/** The editor path works with unsaved code, scratch files and projects without Git. */
public final class TypingVideoAction extends DumbAwareAction {
    @Override public ActionUpdateThread getActionUpdateThread() { return ActionUpdateThread.EDT; }
    @Override public void update(AnActionEvent e) {
        e.getPresentation().setEnabled(e.getData(CommonDataKeys.EDITOR) != null);
    }
    @Override public void actionPerformed(AnActionEvent e) {
        var editor = e.getData(CommonDataKeys.EDITOR);
        if (editor == null) return;
        var selection = editor.getSelectionModel();
        int start = selection.hasSelection() ? selection.getSelectionStart() : 0;
        int end = selection.hasSelection() ? selection.getSelectionEnd() : editor.getDocument().getTextLength();
        if (end - start > TypingMovie.MAX_CHARS || editor.getCaretModel().getCaretCount() != 1) {
            Messages.showInfoMessage(e.getProject(), "Select a single block of up to 10,000 characters.", "Let Code Replay");
            return;
        }
        var file = e.getData(CommonDataKeys.VIRTUAL_FILE);
        String title = file == null ? "Code" : file.getName();
        String code = editor.getDocument().getCharsSequence().subSequence(start, end).toString();
        VideoDialog.open(e.getProject(), List.of(new TypingMovie.Scene(title, "Let  /  Code Replay", code)));
    }
}
