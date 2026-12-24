package dev.let.minimap;

import com.intellij.openapi.editor.Editor;
import com.intellij.openapi.editor.EditorFactory;
import com.intellij.openapi.editor.EditorKind;
import com.intellij.openapi.editor.event.EditorFactoryEvent;
import com.intellij.openapi.editor.event.EditorFactoryListener;
import com.intellij.openapi.editor.ex.EditorEx;
import java.awt.BorderLayout;
import java.awt.Component;
import java.awt.Container;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import javax.swing.JComponent;
import javax.swing.SwingUtilities;

/** Attaches and detaches a {@link MinimapPanel} on every main code editor. */
public final class MinimapInstaller implements EditorFactoryListener {
    private static final Map<Editor, MinimapPanel> ATTACHED = new ConcurrentHashMap<>();

    static {
        MinimapSettings.addListener(() -> SwingUtilities.invokeLater(MinimapInstaller::repositionAll));
    }

    @Override
    public void editorCreated(EditorFactoryEvent event) {
        Editor editor = event.getEditor();
        if (!(editor instanceof EditorEx ex)) return;
        if (editor.getEditorKind() != EditorKind.MAIN_EDITOR || editor.isOneLineMode()) return;
        SwingUtilities.invokeLater(() -> attach(ex));
    }

    @Override
    public void editorReleased(EditorFactoryEvent event) {
        Editor editor = event.getEditor();
        MinimapPanel panel = ATTACHED.remove(editor);
        if (panel != null) {
            SwingUtilities.invokeLater(() -> detach(panel));
        }
    }

    public static void attachAllOpen() {
        for (Editor editor : EditorFactory.getInstance().getAllEditors()) {
            if (editor instanceof EditorEx ex
                    && editor.getEditorKind() == EditorKind.MAIN_EDITOR
                    && !editor.isOneLineMode()) {
                attach(ex);
            }
        }
    }

    private static void attach(EditorEx editor) {
        if (editor.isDisposed() || ATTACHED.containsKey(editor)) return;
        JComponent root = editor.getComponent();
        if (!(root.getLayout() instanceof BorderLayout layout)) return;

        String constraint = MinimapSettings.isRightSide() ? BorderLayout.EAST : BorderLayout.WEST;
        Component existing = layout.getLayoutComponent(constraint);
        if (existing != null && !(existing instanceof MinimapPanel)) {
            return;
        }

        MinimapPanel panel = new MinimapPanel(editor);
        ATTACHED.put(editor, panel);
        root.add(panel, constraint);
        root.revalidate();
        root.repaint();
    }

    private static void detach(MinimapPanel panel) {
        Container parent = panel.getParent();
        if (parent != null) {
            parent.remove(panel);
            parent.revalidate();
            parent.repaint();
        }
        panel.shutdown();
    }

    private static void repositionAll() {
        String wanted = MinimapSettings.isRightSide() ? BorderLayout.EAST : BorderLayout.WEST;
        for (Map.Entry<Editor, MinimapPanel> entry : ATTACHED.entrySet()) {
            Editor editor = entry.getKey();
            MinimapPanel panel = entry.getValue();
            if (editor.isDisposed()) continue;
            JComponent root = editor.getComponent();
            if (!(root.getLayout() instanceof BorderLayout layout)) continue;
            if (layout.getLayoutComponent(wanted) == panel) continue;
            Component occupant = layout.getLayoutComponent(wanted);
            if (occupant != null && occupant != panel) continue;
            root.remove(panel);
            root.add(panel, wanted);
            root.revalidate();
            root.repaint();
        }
    }
}
