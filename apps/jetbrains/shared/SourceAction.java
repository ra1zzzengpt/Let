package dev.let.shared;

import com.intellij.openapi.actionSystem.*;
import com.intellij.openapi.progress.*;
import com.intellij.openapi.project.*;
import com.intellij.openapi.ui.Messages;
import java.io.IOException;
import java.nio.file.Path;

/** Shared background scan. Rendering/model creation also runs outside the event thread. */
public abstract class SourceAction<T> extends DumbAwareAction {
    private final String title;
    protected SourceAction(String title) { this.title = title; }
    protected abstract T prepare(Path root, Sources.Snapshot sources, Runnable check);
    protected abstract void show(Project project, Path root, T result);

    @Override public ActionUpdateThread getActionUpdateThread() { return ActionUpdateThread.BGT; }
    @Override public void update(AnActionEvent event) {
        var project = event.getProject();
        event.getPresentation().setEnabled(project != null && project.getBasePath() != null);
    }
    @Override public void actionPerformed(AnActionEvent event) {
        var project = event.getProject();
        if (project == null || project.getBasePath() == null) return;
        var selected = event.getData(CommonDataKeys.VIRTUAL_FILE);
        Path root = selected != null && selected.isDirectory() && selected.isInLocalFileSystem()
                ? selected.toNioPath() : Path.of(project.getBasePath());
        ProgressManager.getInstance().run(new Task.Backgroundable(project, title, true) {
            private T result;
            private String error;
            @Override public void run(ProgressIndicator indicator) {
                try {
                    var sources = Sources.collect(root, p -> indicator.checkCanceled());
                    if (sources.files().isEmpty()) error = "No readable UTF-8 sources here.";
                    else result = prepare(root, sources, indicator::checkCanceled);
                } catch (IOException ex) { error = ex.toString(); }
            }
            @Override public void onSuccess() {
                if (project.isDisposed()) return;
                if (error != null) Messages.showInfoMessage(project, error, title);
                else show(project, root, result);
            }
        });
    }
}
