package dev.let.replay;

import com.intellij.openapi.actionSystem.*;
import com.intellij.openapi.project.*;
import com.intellij.openapi.ui.DialogWrapper;
import com.intellij.ui.components.JBScrollPane;
import dev.let.shared.Git;
import java.awt.*;
import java.nio.file.Path;
import java.util.Collections;
import java.util.List;
import javax.swing.*;

public final class ReplayAction extends DumbAwareAction {
    @Override public ActionUpdateThread getActionUpdateThread() { return ActionUpdateThread.BGT; }
    @Override public void update(AnActionEvent e) { e.getPresentation().setEnabled(e.getProject() != null); }
    @Override public void actionPerformed(AnActionEvent e) {
        Project project = e.getProject();
        if (project == null || project.getBasePath() == null) return;
        var file = e.getData(CommonDataKeys.VIRTUAL_FILE);
        var selected = file != null && !file.isDirectory() && file.isInLocalFileSystem() ? file.toNioPath() : null;
        new Replay(project, Path.of(project.getBasePath()), selected).show();
    }

    private static final class Replay extends DialogWrapper {
        private final Path projectDir, file;
        private final JComboBox<String> source = new JComboBox<>();
        private final JComboBox<String> speed = new JComboBox<>(new String[]{"0.5×", "1×", "2×", "4×"});
        private final JTextArea code = new JTextArea(30, 94);
        private final JButton play = new JButton("Play");
        private final JSlider slider = new JSlider(0, 0, 0);
        private final Timer timer = new Timer(1200, e -> advance());
        private List<Git.Commit> history = List.of();
        private SwingWorker<?, ?> task;
        private boolean playing;

        Replay(Project project, Path dir, Path file) {
            super(project);
            projectDir = dir;
            this.file = file;
            setTitle("Let Code Replay");
            init();
            reload();
        }
        @Override protected Action[] createActions() { return new Action[]{getCancelAction()}; }
        @Override protected JComponent createCenterPanel() {
            var frame = new JPanel(new BorderLayout(8, 8));
            var bar = new JPanel(new BorderLayout(8, 8));
            source.addItem("Project diff");
            if (file != null) source.addItem("File · " + file.getFileName());
            source.setSelectedIndex(file == null ? 0 : 1);
            source.addActionListener(e -> reload());
            frame.add(source, BorderLayout.NORTH);
            speed.setSelectedIndex(1);
            speed.addActionListener(e -> {
                timer.setInitialDelay(2400 >> speed.getSelectedIndex());
                if (timer.isRunning()) timer.restart();
            });
            timer.setRepeats(false);
            play.addActionListener(e -> {
                if (playing) { pause(); return; }
                playing = true;
                play.setText("Pause");
                if (slider.getValue() == slider.getMaximum()) slider.setValue(0);
                else timer.restart();
            });
            slider.addChangeListener(e -> { if (!slider.getValueIsAdjusting()) frame(); });
            bar.add(play, BorderLayout.WEST);
            bar.add(slider);
            bar.add(speed, BorderLayout.EAST);
            code.setEditable(false);
            code.setFont(new Font(Font.MONOSPACED, Font.PLAIN, 14));
            frame.add(new JBScrollPane(code));
            frame.add(bar, BorderLayout.SOUTH);
            return frame;
        }
        private void pause() { timer.stop(); playing = false; play.setText("Play"); }
        private void advance() {
            if (slider.getValue() == slider.getMaximum()) pause();
            else slider.setValue(slider.getValue() + 1);
        }
        private void reload() {
            pause();
            if (task != null) task.cancel(true);
            history = List.of();
            code.setText("Loading local history…");
            slider.setEnabled(false);
            play.setEnabled(false);
            boolean single = source.getSelectedIndex() == 1;
            task = new SwingWorker<List<Git.Commit>, Void>() {
                protected List<Git.Commit> doInBackground() throws Exception {
                    var data = Git.history(single ? file.getParent() : projectDir, single ? file.getFileName().toString() : null);
                    Collections.reverse(data);
                    return data;
                }
                protected void done() {
                    if (isCancelled() || this != task) return;
                    try {
                        var data = get();
                        slider.setValue(0);
                        slider.setMaximum(data.size() - 1);
                        history = data;
                        slider.setEnabled(true);
                        frame();
                    } catch (Exception ex) { code.setText(ex.getMessage()); }
                }
            };
            task.execute();
        }
        private void frame() {
            if (history.isEmpty()) return;
            timer.stop();
            if (task != null && !task.isDone()) task.cancel(true);
            int index = slider.getValue();
            var commit = history.get(index);
            boolean single = source.getSelectedIndex() == 1;
            setTitle("Let Code Replay · " + (index + 1) + "/" + history.size() + " · " + commit.shortId());
            task = new SwingWorker<String, Void>() {
                protected String doInBackground() throws Exception {
                    if (!single) return Git.read(projectDir, "show", "--format=", "--no-ext-diff", "--no-textconv", commit.hash(), "--");
                    String body = Git.read(file.getParent(), "cat-file", "blob", commit.hash() + ":./" + file.getFileName());
                    return body.indexOf('\0') >= 0 ? "Binary file" : body;
                }
                protected void done() {
                    if (isCancelled() || this != task) return;
                    String content;
                    try { content = get(); }
                    catch (Exception ex) { content = ex.getMessage(); }
                    code.setText(commit + "\n" + commit.author() + "\n\n" + content);
                    code.setCaretPosition(0);
                    play.setEnabled(history.size() > 1);
                    if (index == history.size() - 1) pause();
                    else if (playing) timer.restart();
                }
            };
            task.execute();
        }
        @Override protected void dispose() {
            pause();
            if (task != null) task.cancel(true);
            super.dispose();
        }
    }
}
