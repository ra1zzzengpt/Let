package dev.let.shared;

import com.intellij.openapi.ide.CopyPasteManager;
import com.intellij.openapi.project.Project;
import com.intellij.openapi.ui.DialogWrapper;
import com.intellij.openapi.ui.Messages;
import com.intellij.ui.components.JBScrollPane;
import java.awt.*;
import java.awt.datatransfer.*;
import java.awt.event.ActionEvent;
import java.awt.image.BufferedImage;
import java.io.*;
import javax.imageio.ImageIO;
import javax.swing.*;

public final class ImagePreview extends DialogWrapper {
    private final BufferedImage image;
    private final String filename;
    private final Project project;

    public ImagePreview(Project project, String title, String filename, BufferedImage image) {
        super(project);
        this.project = project;
        this.image = image;
        this.filename = filename;
        setTitle(title + " · " + image.getWidth() + " × " + image.getHeight());
        setOKButtonText("Copy image");
        init();
    }

    @Override protected JComponent createCenterPanel() {
        var scroll = new JBScrollPane(new JLabel(new ImageIcon(image)));
        scroll.setPreferredSize(new Dimension(Math.min(900, image.getWidth() + 24), Math.min(540, image.getHeight() + 24)));
        return scroll;
    }

    @Override protected Action[] createActions() {
        return new Action[]{getOKAction(), new AbstractAction("Save PNG…") {
            public void actionPerformed(ActionEvent event) { save(); }
        }, getCancelAction()};
    }

    @Override protected void doOKAction() {
        CopyPasteManager.getInstance().setContents(new Transferable() {
            public DataFlavor[] getTransferDataFlavors() { return new DataFlavor[]{DataFlavor.imageFlavor}; }
            public boolean isDataFlavorSupported(DataFlavor f) { return DataFlavor.imageFlavor.equals(f); }
            public Object getTransferData(DataFlavor f) throws UnsupportedFlavorException {
                if (!isDataFlavorSupported(f)) throw new UnsupportedFlavorException(f);
                return image;
            }
        });
        super.doOKAction();
    }

    private void save() {
        JFileChooser chooser = new JFileChooser();
        chooser.setSelectedFile(new File(filename + ".png"));
        if (chooser.showSaveDialog(getContentPane()) != JFileChooser.APPROVE_OPTION) return;
        File file = chooser.getSelectedFile();
        if (!file.getName().endsWith(".png")) file = new File(file + ".png");
        if (file.exists() && Messages.showYesNoDialog(project, "Replace " + file.getName() + "?", "Save PNG",
                Messages.getQuestionIcon()) != Messages.YES) return;
        try {
            ImageIO.write(image, "png", file);
            close(OK_EXIT_CODE);
        } catch (IOException ex) {
            Messages.showErrorDialog(project, ex.getMessage(), "Save PNG");
        }
    }
}
