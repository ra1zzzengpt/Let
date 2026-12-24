package dev.let.minimap;

import com.intellij.openapi.project.DumbAware;
import com.intellij.openapi.project.Project;
import com.intellij.openapi.util.Disposer;
import com.intellij.openapi.util.IconLoader;
import com.intellij.openapi.wm.ToolWindow;
import com.intellij.openapi.wm.ToolWindowAnchor;
import com.intellij.openapi.wm.ToolWindowFactory;
import com.intellij.openapi.wm.ToolWindowManager;
import com.intellij.openapi.wm.ex.ToolWindowManagerListener;
import java.awt.BorderLayout;
import java.util.concurrent.atomic.AtomicBoolean;
import javax.swing.Icon;
import javax.swing.JPanel;
import javax.swing.SwingUtilities;

/**
 * Right-stripe toggle button placed alongside Database and AI Chat.
 *
 * <p>Clicking the stripe icon toggles the in-editor minimap on or off without
 * opening an empty side drawer or dismissing an open Database/AI Chat pane.
 */
public final class MinimapToolWindow implements ToolWindowFactory, DumbAware {
    public static final String ID = "Let Minimap";

    private static final Icon ICON_ON = IconLoader.getIcon("/icons/minimap.svg", MinimapToolWindow.class);
    private static final Icon ICON_OFF = IconLoader.getIcon("/icons/minimap-off.svg", MinimapToolWindow.class);

    @Override
    public boolean isDoNotActivateOnStart() {
        return true;
    }

    @Override
    public void init(ToolWindow window) {
        Project project = window.getProject();
        syncVisuals(window);

        Runnable settingsHook = () -> SwingUtilities.invokeLater(() -> {
            if (!window.isDisposed()) {
                syncVisuals(window);
            }
        });
        MinimapSettings.addListener(settingsHook);
        Disposer.register(window.getDisposable(), () -> MinimapSettings.removeListener(settingsHook));

        AtomicBoolean handling = new AtomicBoolean(false);
        String[] activeRightId = {null};
        String[] recentRightId = {null};
        long[] recentHiddenAt = {0L};

        project.getMessageBus()
                .connect(window.getDisposable())
                .subscribe(ToolWindowManagerListener.TOPIC, new ToolWindowManagerListener() {
                    private void onMinimapClicked(ToolWindow shown) {
                        if (!handling.compareAndSet(false, true)) return;

                        String restoreId = activeRightId[0];
                        if (restoreId == null
                                && recentRightId[0] != null
                                && System.currentTimeMillis() - recentHiddenAt[0] < 500) {
                            restoreId = recentRightId[0];
                        }
                        String targetToRestore = restoreId;

                        boolean next = !MinimapSettings.isEnabled();
                        MinimapSettings.setEnabled(next);
                        if (next) {
                            MinimapInstaller.attachAllOpen();
                        }
                        syncVisuals(shown);

                        SwingUtilities.invokeLater(() -> {
                            try {
                                if (!shown.isDisposed() && shown.isVisible()) {
                                    shown.hide();
                                }
                                if (targetToRestore != null && !project.isDisposed()) {
                                    ToolWindow prev = ToolWindowManager.getInstance(project).getToolWindow(targetToRestore);
                                    if (prev != null && !prev.isVisible() && prev.getAnchor() == ToolWindowAnchor.RIGHT) {
                                        prev.show();
                                    }
                                }
                            } finally {
                                handling.set(false);
                            }
                        });
                    }

                    @Override
                    public void stateChanged(
                            ToolWindowManager manager,
                            ToolWindow tw,
                            ToolWindowManagerEventType changeType
                    ) {
                        if (tw == null) return;
                        if (ID.equals(tw.getId())) {
                            if (tw.isVisible()) {
                                onMinimapClicked(tw);
                            }
                            return;
                        }
                        if (tw.getAnchor() != ToolWindowAnchor.RIGHT) return;
                        if (tw.isVisible()) {
                            activeRightId[0] = tw.getId();
                            recentRightId[0] = tw.getId();
                        } else if (tw.getId().equals(activeRightId[0])) {
                            activeRightId[0] = null;
                            recentRightId[0] = tw.getId();
                            recentHiddenAt[0] = System.currentTimeMillis();
                        }
                    }

                    @Override
                    public void toolWindowShown(ToolWindow shown) {
                        if (ID.equals(shown.getId())) {
                            onMinimapClicked(shown);
                        }
                    }
                });
    }

    @Override
    public void createToolWindowContent(Project project, ToolWindow window) {
        var manager = window.getContentManager();
        var content = manager.getFactory().createContent(new JPanel(new BorderLayout()), "", false);
        manager.addContent(content);
    }

    private static void syncVisuals(ToolWindow window) {
        boolean on = MinimapSettings.isEnabled();
        window.setIcon(on ? ICON_ON : ICON_OFF);
        window.setStripeTitle(on ? "Let Minimap (On)" : "Let Minimap (Off)");
    }
}
