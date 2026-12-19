package dev.let.replay;

import com.intellij.openapi.project.Project;
import com.intellij.openapi.ui.DialogWrapper;
import com.intellij.openapi.ui.Messages;
import java.awt.*;
import java.awt.image.BufferedImage;
import java.nio.file.*;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.CancellationException;
import javax.swing.*;
import javax.swing.filechooser.FileNameExtensionFilter;

/** Preview uses exactly the same timeline and renderer as the exported MP4. */
public final class VideoDialog extends DialogWrapper {
    private final Project project;
    private final List<TypingMovie.Scene> scenes;
    private final boolean entireProject, changes;
    private final JComboBox<Integer> transition = new JComboBox<>(TypingMovie.SWITCH_MS.toArray(Integer[]::new));
    private final int skipped;
    private final JComboBox<String> files = new JComboBox<>();
    private boolean syncingFile;
    private final JComboBox<TypingMovie.Style> style = new JComboBox<>(TypingMovie.Style.values());
    private final JComboBox<Integer> speed = new JComboBox<>(TypingMovie.SPEEDS.toArray(Integer[]::new));
    private final JComboBox<String> size = new JComboBox<>(new String[]{"1080p", "720p"});
    private final JLabel screen = new JLabel(), time = new JLabel();
    private final JButton play = new JButton("Play");
    private final JSlider slider = new JSlider(0, 1, 0);
    private final JProgressBar progress = new JProgressBar(0, 100);
    private final BufferedImage preview = new BufferedImage(768, 432, BufferedImage.TYPE_INT_RGB);
    private final Timer timer = new Timer(33, e -> advance());
    private TypingMovie movie;
    private long started;
    private Mp4 encoder;
    private boolean closing, poster, jobCancelled;

    public static void open(Project project, List<TypingMovie.Scene> scenes) {
        if (scenes.stream().noneMatch(TypingMovie.Scene::hasContent)) {
            Messages.showInfoMessage(project, "No text changes or code to animate.", "Let Code Replay");
            return;
        }
        new VideoDialog(project, scenes, false, 0).show();
    }

    public static void openProject(Project project, ProjectSources.Snapshot snapshot) {
        new VideoDialog(project, snapshot.scenes(), true, snapshot.skipped()).show();
    }

    private VideoDialog(Project project, List<TypingMovie.Scene> scenes, boolean entireProject, int skipped) {
        super(project);
        this.project = project;
        this.scenes = List.copyOf(scenes);
        this.entireProject = entireProject;
        this.changes = !scenes.getFirst().edits().isEmpty();
        this.skipped = skipped;
        setTitle(entireProject ? "Let Code Replay · Entire project" : "Let Code Replay · Typing video");
        setOKButtonText("Export MP4…");
        setCancelButtonText("Close");
        init();
        rebuild();
    }

    @Override protected JComponent createCenterPanel() {
        JPanel panel = new JPanel(new BorderLayout(8, 8));
        var tools = new JPanel(new FlowLayout(FlowLayout.LEFT));
        if (entireProject) speed.setModel(new DefaultComboBoxModel<>(TypingMovie.PROJECT_SPEEDS.toArray(Integer[]::new)));
        speed.setSelectedItem(entireProject ? 3000 : 40);
        transition.setSelectedItem(entireProject ? 100 : 400);
        speed.setMaximumRowCount(12);
        tools.add(new JLabel("Style")); tools.add(style);
        tools.add(new JLabel("Characters / s")); tools.add(speed);
        if (entireProject || changes) {
            tools.add(new JLabel("Switch (ms)"));
            tools.add(transition);
            transition.setToolTipText("Total file transition time, including opening and closing. 0 = instant cut.");
            transition.addActionListener(e -> rebuild());
        }
        tools.add(new JLabel("Video")); tools.add(size); tools.add(new JLabel("30 fps"));
        JPanel header = new JPanel(new BorderLayout(8, 4));
        header.add(tools, BorderLayout.NORTH);
        if (entireProject || changes) {
            var navigation = new JPanel(new BorderLayout(8, 4));
            String summary = scenes.size() + (changes ? " changes" : " files") + (skipped > 0 ? " · skipped " + skipped : "");
            navigation.add(new JLabel(summary), BorderLayout.WEST);
            files.setPrototypeDisplayValue("src/main/example/SomeFile.java");
            files.setModel(new DefaultComboBoxModel<>(scenes.stream().map(s -> changes ? s.subtitle().substring(0, 8) + " · " + s.title() : s.subtitle()).toArray(String[]::new)));
            files.setToolTipText("Jump to a file in the video. Export always includes all listed files.");
            files.addActionListener(e -> {
                if (syncingFile || movie == null || files.getSelectedIndex() < 0) return;
                pause();
                poster = false;
                slider.setValue(movie.sceneFrame(files.getSelectedIndex()));
            });
            navigation.add(files);
            navigation.add(new JLabel(changes ? "Red: deleted code · Green: new code. Check both versions before sharing." : "Review saved files before sharing. All listed files will be exported."), BorderLayout.SOUTH);
            header.add(navigation);
        }
        panel.add(header, BorderLayout.NORTH);
        style.addActionListener(e -> rebuild());
        speed.addActionListener(e -> rebuild());
        screen.setIcon(new ImageIcon(preview));
        panel.add(screen);
        var transport = new JPanel(new BorderLayout(12, 4));
        play.addActionListener(e -> {
            if (timer.isRunning()) pause();
            else {
                if (poster || slider.getValue() == slider.getMaximum()) slider.setValue(0);
                poster = false;
                started = System.nanoTime() - slider.getValue() * 1_000_000_000L / TypingMovie.FPS;
                timer.start();
                play.setText("Pause");
            }
        });
        slider.addChangeListener(e -> {
            poster = false;
            if (slider.getValueIsAdjusting()) pause();
            draw();
        });
        transport.add(play, BorderLayout.WEST);
        transport.add(slider);
        transport.add(time, BorderLayout.EAST);
        progress.setStringPainted(true);
        progress.setVisible(false);
        transport.add(progress, BorderLayout.SOUTH);
        panel.add(transport, BorderLayout.SOUTH);
        return panel;
    }

    private void rebuild() {
        pause();
        var palette = (TypingMovie.Style) style.getSelectedItem();
        int selected = movie == null ? 0 : movie.sceneIndex(slider.getValue());
        int cps = (Integer) speed.getSelectedItem();
        int ms = (Integer) transition.getSelectedItem();
        movie = entireProject ? TypingMovie.project(scenes, cps, palette, ms)
                : changes ? TypingMovie.changes(scenes, cps, palette, ms) : new TypingMovie(scenes, cps, palette);
        slider.setMaximum(movie.frames() - 1);
        int frame = Math.min(movie.frames() - 1, 3 * TypingMovie.FPS);
        if (entireProject || changes) {
            int first = movie.sceneFrame(selected);
            int next = selected + 1 < scenes.size() ? movie.sceneFrame(selected + 1) : movie.frames();
            frame = Math.min(first + TypingMovie.FPS, first + (next - first) / 2);
            if (movie.sceneIndex(frame) != selected) frame = first;
        }
        slider.setValue(frame);
        draw();
        poster = true;
        boolean tooLong = !entireProject && !changes && movie.seconds() > 300;
        setOKActionEnabled(!tooLong);
        setErrorText(tooLong ? "Maximum length is 5 minutes. Increase speed or select fewer lines." : null);
    }
    private void draw() {
        movie.paint(preview, slider.getValue());
        screen.repaint();
        if ((entireProject || changes) && movie.sceneIndex(slider.getValue()) != files.getSelectedIndex()) {
            syncingFile = true;
            try { files.setSelectedIndex(movie.sceneIndex(slider.getValue())); }
            finally { syncingFile = false; }
        }
        time.setText(String.format(Locale.ROOT, "%.1f / %.1f s", slider.getValue() / (double) TypingMovie.FPS, movie.seconds()));
    }
    private void advance() {
        long frame = (System.nanoTime() - started) * TypingMovie.FPS / 1_000_000_000L;
        slider.setValue((int) Math.min(slider.getMaximum(), frame));
        if (frame >= slider.getMaximum()) pause();
    }
    private void pause() { timer.stop(); play.setText("Play"); }

    @Override protected void doOKAction() {
        if (encoder != null) return;
        pause();
        var chooser = new JFileChooser();
        chooser.setFileFilter(new FileNameExtensionFilter("MP4 video", "mp4"));
        chooser.setSelectedFile(new java.io.File(entireProject ? "project-replay.mp4" : "code-replay.mp4"));
        if (chooser.showSaveDialog(getContentPane()) != JFileChooser.APPROVE_OPTION) return;
        Path selected = chooser.getSelectedFile().toPath();
        Path destination = selected.toString().toLowerCase(Locale.ROOT).endsWith(".mp4") ? selected : Path.of(selected + ".mp4");
        if (Files.exists(destination) && Messages.showYesNoDialog(project, "Replace " + destination.getFileName() + "?",
                "Export MP4", Messages.getQuestionIcon()) != Messages.YES) return;
        final int width = size.getSelectedIndex() == 0 ? 1920 : 1280;
        final Mp4 job = new Mp4();
        encoder = job;
        setBusy(true);
        setErrorText(null);
        new SwingWorker<Void, Integer>() {
            protected Void doInBackground() throws Exception {
                job.encode(movie, destination, width, value -> publish(value));
                return null;
            }
            protected void process(List<Integer> updates) {
                if (closing) return;
                progress.setValue(updates.getLast());
                slider.setValue((int) ((long) slider.getMaximum() * progress.getValue() / 100));
            }
            protected void done() {
                if (closing) return;
                encoder = null;
                setBusy(false);
                try {
                    get();
                    Messages.showInfoMessage(project, "Saved video to\n" + destination, "Let Code Replay");
                } catch (Exception ex) {
                    Throwable reason = ex.getCause() == null ? ex : ex.getCause();
                    if (!jobCancelled && !(reason instanceof CancellationException))
                        setErrorText("Check FFmpeg (libx264) and the destination. " + reason.getMessage());
                }
            }
        }.execute();
    }
    private void setBusy(boolean busy) {
        if (busy) jobCancelled = false;
        progress.setValue(0);
        progress.setVisible(busy);
        for (var item : new JComponent[]{size, style, files, slider, play, transition, speed}) item.setEnabled(!busy);
        setCancelButtonText(busy ? "Cancel export" : "Close");
        setOKActionEnabled(!busy);
    }
    @Override public void doCancelAction() {
        if (encoder != null) { jobCancelled = true; encoder.cancel(); }
        else super.doCancelAction();
    }
    @Override protected void dispose() {
        closing = true;
        pause();
        if (encoder != null) encoder.cancel();
        super.dispose();
    }
}
