package dev.let.codepet;

import com.intellij.ide.util.PropertiesComponent;
import com.intellij.openapi.project.Project;
import com.intellij.openapi.ui.popup.JBPopup;
import com.intellij.openapi.ui.popup.JBPopupFactory;
import com.intellij.openapi.wm.StatusBar;
import com.intellij.openapi.wm.StatusBarWidget;
import com.intellij.openapi.wm.StatusBarWidgetFactory;
import com.intellij.ui.awt.RelativePoint;
import com.intellij.util.Consumer;
import com.intellij.util.ui.JBUI;
import java.awt.Point;
import java.awt.event.HierarchyEvent;
import java.awt.event.HierarchyListener;
import java.awt.event.MouseEvent;
import javax.swing.Icon;
import javax.swing.JComponent;
import javax.swing.JLayeredPane;
import javax.swing.SwingUtilities;
import org.jetbrains.annotations.NotNull;

public final class CodePetFactory implements StatusBarWidgetFactory {
    private static final String ID = "Let.Tux";
    private static final String ROSTER = "dev.let.codepet.roster";
    private static final String REACTIONS = "dev.let.codepet.reactions";

    @Override public @NotNull String getId() { return ID; }
    @Override public @NotNull String getDisplayName() { return "Code Pet"; }
    @Override public @NotNull StatusBarWidget createWidget(@NotNull Project project) {
        var settings = PropertiesComponent.getInstance(project);
        var home = new Habitat(JBUI.scale(56), settings.getValue(ROSTER, Species.PENGUIN.key),
                value -> settings.setValue(ROSTER, value));
        home.configureReactions(settings.getBoolean(REACTIONS, true), value -> settings.setValue(REACTIONS, value, true));
        var widget = new Widget(home);
        IdeEvents.listen(project, home, widget);
        return widget;
    }

    private static final class Widget implements StatusBarWidget, StatusBarWidget.IconPresentation {
        private final Habitat home;
        private final Icon icon = Species.PENGUIN.icon(JBUI.scale(20), 0);
        private final HierarchyListener hierarchy = event -> {
            if ((event.getChangeFlags() & (HierarchyEvent.SHOWING_CHANGED | HierarchyEvent.PARENT_CHANGED)) != 0)
                attach();
        };
        private JComponent bar;
        private JBPopup popup;

        Widget(Habitat home) { this.home = home; }
        @Override public @NotNull String ID() { return ID; }
        @Override public WidgetPresentation getPresentation() { return this; }
        @Override public Icon getIcon() { return icon; }
        @Override public String getTooltipText() { return "Code Pet · Manage pets"; }
        @Override public Consumer<MouseEvent> getClickConsumer() {
            return event -> {
                if (!SwingUtilities.isLeftMouseButton(event) || bar == null) return;
                closeMenu();
                var menu = new PetMenu(home, this::closeMenu);
                popup = JBPopupFactory.getInstance().createComponentPopupBuilder(menu, menu.focusTarget())
                        .setRequestFocus(true).setCancelOnClickOutside(true)
                        .setCancelOnWindowDeactivation(true).createPopup();
                var size = menu.getPreferredSize();
                var point = SwingUtilities.convertPoint(event.getComponent(), event.getPoint(), bar);
                popup.show(new RelativePoint(bar, new Point(point.x - size.width / 2, -size.height - JBUI.scale(8))));
            };
        }
        private void closeMenu() {
            if (popup != null && !popup.isDisposed()) popup.cancel();
            popup = null;
        }
        @Override public void install(@NotNull StatusBar statusBar) {
            bar = statusBar.getComponent();
            bar.addHierarchyListener(hierarchy);
            attach();
        }
        private void attach() {
            JLayeredPane pane = bar != null && bar.isShowing() && bar.getRootPane() != null
                    ? bar.getRootPane().getLayeredPane() : null;
            if (pane != null) home.attach(pane, bar);
            else { closeMenu(); home.detach(); }
        }
        @Override public void dispose() {
            if (bar != null) bar.removeHierarchyListener(hierarchy);
            bar = null;
            closeMenu();
            home.detach();
        }
    }
}
