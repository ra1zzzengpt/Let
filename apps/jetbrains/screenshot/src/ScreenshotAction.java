package dev.let.screenshot;

import com.intellij.openapi.actionSystem.*;
import com.intellij.openapi.editor.ex.EditorEx;
import com.intellij.openapi.project.DumbAwareAction;
import com.intellij.openapi.ui.Messages;
import dev.let.shared.ImagePreview;
import java.awt.Color;
import java.util.ArrayList;

public final class ScreenshotAction extends DumbAwareAction {
    @Override public ActionUpdateThread getActionUpdateThread() { return ActionUpdateThread.EDT; }
    @Override public void update(AnActionEvent event) {
        var editor = event.getData(CommonDataKeys.EDITOR);
        event.getPresentation().setEnabled(editor != null && editor.getSelectionModel().hasSelection());
    }
    @Override public void actionPerformed(AnActionEvent event) {
        var editor = event.getData(CommonDataKeys.EDITOR);
        if (editor == null) return;
        var selection = editor.getSelectionModel();
        int start = selection.getSelectionStart(), end = selection.getSelectionEnd();
        if (end <= start) return;
        try {
            if (end - start > 24000 || editor.getCaretModel().getCaretCount() != 1)
                throw new IllegalArgumentException("Select one block of up to 24,000 characters.");
            String text = editor.getDocument().getCharsSequence().subSequence(start, end).toString();
            var scheme = editor.getColorsScheme();
            var spans = new ArrayList<Snippet.Span>();
            if (editor instanceof EditorEx ex) {
                var tokens = ex.getHighlighter().createIterator(start);
                while (!tokens.atEnd() && tokens.getStart() < end) {
                    var attrs = tokens.getTextAttributes();
                    Color ink = attrs == null ? null : attrs.getForegroundColor();
                    if (ink != null) spans.add(new Snippet.Span(Math.max(0, tokens.getStart() - start),
                            Math.min(text.length(), tokens.getEnd() - start), ink));
                    tokens.advance();
                }
            }
            var file = event.getData(CommonDataKeys.VIRTUAL_FILE);
            var image = Snippet.paint(text, file == null ? "Code" : file.getName(), scheme.getEditorFontName(),
                    scheme.getDefaultBackground(), scheme.getDefaultForeground(), spans, editor.getSettings().getTabSize(event.getProject()));
            new ImagePreview(event.getProject(), "Let Screenshot", "snippet", image).show();
        } catch (IllegalArgumentException ex) {
            Messages.showInfoMessage(event.getProject(), ex.getMessage(), "Let Screenshot");
        }
    }
}
