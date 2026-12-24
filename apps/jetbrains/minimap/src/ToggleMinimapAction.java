package dev.let.minimap;

import com.intellij.openapi.actionSystem.ActionUpdateThread;
import com.intellij.openapi.actionSystem.AnActionEvent;
import com.intellij.openapi.project.DumbAwareAction;

/** Global toggle action available in View, Tools and Find Action. */
public final class ToggleMinimapAction extends DumbAwareAction {
    @Override
    public ActionUpdateThread getActionUpdateThread() {
        return ActionUpdateThread.EDT;
    }

    @Override
    public void update(AnActionEvent event) {
        boolean enabled = MinimapSettings.isEnabled();
        event.getPresentation().setText(enabled ? "Hide Let Minimap" : "Show Let Minimap");
    }

    @Override
    public void actionPerformed(AnActionEvent event) {
        boolean next = !MinimapSettings.isEnabled();
        MinimapSettings.setEnabled(next);
        if (next) {
            MinimapInstaller.attachAllOpen();
        }
    }
}
