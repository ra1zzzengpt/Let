package dev.let.size;

import com.intellij.ide.projectView.*;
import com.intellij.openapi.Disposable;
import com.intellij.openapi.application.ApplicationManager;
import com.intellij.openapi.project.*;
import com.intellij.openapi.vfs.*;
import com.intellij.openapi.vfs.newvfs.BulkFileListener;
import com.intellij.openapi.vfs.newvfs.events.VFileEvent;
import com.intellij.util.Alarm;
import java.io.IOException;
import java.nio.file.Path;
import java.util.*;
import java.util.concurrent.atomic.AtomicLong;

public final class SizeDecorator implements ProjectViewNodeDecorator, DumbAware, Disposable {
    private final Project project;
    private final Path root;
    private final Alarm alarm = new Alarm(Alarm.ThreadToUse.POOLED_THREAD, this);
    private final AtomicLong generation = new AtomicLong();
    private volatile Map<Path,Long> totals = Map.of();
    private volatile boolean disposed;

    public SizeDecorator(Project project) {
        this.project = project;
        String base = project.getBasePath();
        root = base == null ? null : Path.of(base);
        if (root == null || root.getParent() == null) return;
        project.getMessageBus().connect(this).subscribe(VirtualFileManager.VFS_CHANGES, new BulkFileListener() {
            @Override public void after(List<? extends VFileEvent> events) {
                for (var event : events) {
                    if (event.getPath().startsWith(base + "/")) { schedule(); break; }
                }
            }
        });
        schedule();
    }
    private void schedule() {
        if (disposed) return;
        long id = generation.incrementAndGet();
        alarm.cancelAllRequests();
        alarm.addRequest(() -> {
            try { publish(id, Sizes.folders(root, () -> generation.get() != id || disposed)); }
            catch (IOException | SecurityException ex) { publish(id, Map.of()); }
        }, 1500);
    }
    private void publish(long id, Map<Path,Long> sizes) {
        ApplicationManager.getApplication().invokeLater(() -> {
            if (disposed || project.isDisposed() || generation.get() != id) return;
            totals = sizes;
            ProjectView.getInstance(project).refresh();
        });
    }
    @Override public void decorate(ProjectViewNode<?> node, PresentationData data) {
        VirtualFile file = node.getVirtualFile();
        if (file == null || !file.isValid() || !file.isInLocalFileSystem() || file.is(VFileProperty.SYMLINK)) return;
        Long bytes = file.isDirectory() ? totals.get(file.toNioPath()) : Long.valueOf(file.getLength());
        if (bytes == null || bytes < 0) return;
        String previous = data.getLocationString();
        data.setLocationString((previous == null || previous.isBlank() ? "" : previous + " · ") + Sizes.format(bytes));
    }
    @Override public void dispose() { disposed = true; }
}
