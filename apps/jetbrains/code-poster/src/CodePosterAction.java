package dev.let.poster;

import com.intellij.openapi.project.Project;
import com.intellij.openapi.ui.DialogWrapper;
import dev.let.shared.*;
import java.awt.*;
import java.awt.image.BufferedImage;
import java.nio.file.Path;
import javax.swing.*;

public final class CodePosterAction extends SourceAction<Poster> {
    public CodePosterAction() { super("Let Code Poster"); }
    @Override protected Poster scan(Path root, Runnable check) throws java.io.IOException {
        var snapshot = Sources.collect(root, p -> check.run());
        if (snapshot.files().isEmpty()) throw new java.io.IOException("No readable UTF-8 sources here.");
        return new Poster(String.valueOf(root.getFileName()), snapshot.files());
    }
    @Override protected void show(Project project, Path root, Poster result) {
        new Preview(project, result).show();
    }
    private static final class Preview extends DialogWrapper {
        private final Project project;
        private final Poster poster;
        private final JLabel preview = new JLabel("Rendering…", SwingConstants.CENTER);
        private final JComboBox<Poster.Palette> palette = new JComboBox<>(Poster.Palette.values());
        private SwingWorker<BufferedImage,Void> worker;
        private BufferedImage image;
        Preview(Project project, Poster poster) {
            super(project);
            this.project = project; this.poster = poster;
            setTitle("Let Code Poster · 2400 × 3200"); setOKButtonText("Review and export…");
            init(); refresh();
        }
        @Override protected JComponent createCenterPanel() {
            var panel = new JPanel(new BorderLayout(8, 8));
            palette.addActionListener(e -> refresh());
            panel.add(palette, BorderLayout.NORTH);
            preview.setPreferredSize(new Dimension(405, 540));
            panel.add(preview);
            panel.add(new JLabel("Real source text · check for private details before sharing."), BorderLayout.SOUTH);
            return panel;
        }
        private void refresh() {
            if (worker != null) worker.cancel(true);
            setOKActionEnabled(false);
            var colors = (Poster.Palette)palette.getSelectedItem();
            worker = new SwingWorker<>() {
                private ImageIcon icon;
                @Override protected BufferedImage doInBackground() {
                    var result = poster.render(colors, () -> {
                        if (isCancelled()) throw new java.util.concurrent.CancellationException();
                    });
                    icon = new ImageIcon(result.getScaledInstance(405, 540, Image.SCALE_AREA_AVERAGING));
                    return result;
                }
                @Override protected void done() {
                    if (worker != this || isCancelled()) return;
                    try {
                        image = get(); preview.setText(""); preview.setIcon(icon); setOKActionEnabled(true);
                    } catch (Exception error) { preview.setIcon(null); preview.setText("Could not render poster."); }
                }
            };
            worker.execute();
        }
        @Override protected void doOKAction() {
            new ImagePreview(project, "Let Code Poster", "code-poster", image).show();
        }
        @Override protected void dispose() {
            if (worker != null) worker.cancel(true);
            super.dispose();
        }
    }
}
