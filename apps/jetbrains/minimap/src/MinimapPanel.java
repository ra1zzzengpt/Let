package dev.let.minimap;

import com.intellij.openapi.Disposable;
import com.intellij.openapi.application.ApplicationManager;
import com.intellij.openapi.editor.Document;
import com.intellij.openapi.editor.FoldRegion;
import com.intellij.openapi.editor.LogicalPosition;
import com.intellij.openapi.editor.VisualPosition;
import com.intellij.openapi.editor.colors.EditorColors;
import com.intellij.openapi.editor.colors.EditorColorsListener;
import com.intellij.openapi.editor.colors.EditorColorsManager;
import com.intellij.openapi.editor.colors.EditorColorsScheme;
import com.intellij.openapi.editor.event.CaretEvent;
import com.intellij.openapi.editor.event.CaretListener;
import com.intellij.openapi.editor.event.DocumentEvent;
import com.intellij.openapi.editor.event.DocumentListener;
import com.intellij.openapi.editor.event.SelectionEvent;
import com.intellij.openapi.editor.event.SelectionListener;
import com.intellij.openapi.editor.event.VisibleAreaEvent;
import com.intellij.openapi.editor.event.VisibleAreaListener;
import com.intellij.openapi.editor.ex.EditorEx;
import com.intellij.openapi.editor.ex.FoldingListener;
import com.intellij.openapi.editor.ex.RangeHighlighterEx;
import com.intellij.openapi.editor.highlighter.HighlighterIterator;
import com.intellij.openapi.editor.impl.event.MarkupModelListener;
import com.intellij.openapi.editor.markup.HighlighterLayer;
import com.intellij.openapi.editor.markup.RangeHighlighter;
import com.intellij.openapi.editor.markup.TextAttributes;
import com.intellij.openapi.util.Disposer;
import java.awt.BasicStroke;
import java.awt.Color;
import java.awt.Container;
import java.awt.Cursor;
import java.awt.Dimension;
import java.awt.Font;
import java.awt.FontMetrics;
import java.awt.GradientPaint;
import java.awt.Graphics;
import java.awt.Graphics2D;
import java.awt.RenderingHints;
import java.awt.event.MouseAdapter;
import java.awt.event.MouseEvent;
import java.awt.event.MouseWheelEvent;
import java.awt.image.BufferedImage;
import java.util.ArrayList;
import java.util.List;
import javax.swing.JCheckBoxMenuItem;
import javax.swing.JComponent;
import javax.swing.JMenu;
import javax.swing.JMenuItem;
import javax.swing.JPopupMenu;
import javax.swing.JRadioButtonMenuItem;
import javax.swing.SwingUtilities;
import javax.swing.Timer;
import javax.swing.UIManager;

/**
 * Interactive VS Code-style code minimap panel attached beside an IntelliJ editor,
 * featuring miniature character rendering, inner drop shadow, translucent viewport
 * slider, Ctrl+Wheel zooming, and drag-to-resize on the inner edge and corners.
 */
public final class MinimapPanel extends JComponent implements Disposable {
    private static final int REBUILD_DEBOUNCE_MS = 65;
    private static final int SHADOW_WIDTH = 6;
    private static final int MAX_LINE_CHARS = 800;
    private static final Font BADGE_FONT = new Font(Font.SANS_SERIF, Font.PLAIN, 11);

    private final EditorEx editor;
    private final Timer rebuildTimer;
    private final Runnable settingsListener;

    private BufferedImage cachedImage;
    private boolean dirty = true;
    private int cacheWidth;
    private int cacheHeight;
    private int cacheFirstLine = -1;
    private int cacheLastLine = -1;
    private int cacheMapScrollY = -1;
    private int cacheScaleLevel = -1;
    private int cacheRenderScale = -1;
    private boolean cacheSyntaxColors = true;
    private boolean cacheRenderChars = true;
    private int cacheBgRgb;
    private int cacheFgRgb;
    private long cacheStamp = -1;

    private boolean hovered;
    private int hoverY = -1;
    private MinimapLayout.ResizeZone hoverResizeZone = MinimapLayout.ResizeZone.NONE;

    private boolean dragging;
    private boolean draggingSlider;
    private int sliderGrabOffset;

    private boolean resizing;
    private MinimapLayout.ResizeZone activeResizeZone = MinimapLayout.ResizeZone.NONE;
    private int resizeStartScreenX;
    private int resizeStartWidth;
    private int liveWidth = -1;

    private boolean disposed;

    public MinimapPanel(EditorEx editor) {
        this.editor = editor;
        setOpaque(true);
        setFocusable(false);
        setCursor(Cursor.getPredefinedCursor(Cursor.DEFAULT_CURSOR));
        updatePreferredSize();

        this.rebuildTimer = new Timer(REBUILD_DEBOUNCE_MS, e -> {
            dirty = true;
            repaint();
        });
        this.rebuildTimer.setRepeats(false);

        Document doc = editor.getDocument();
        doc.addDocumentListener(new DocumentListener() {
            @Override
            public void documentChanged(DocumentEvent event) {
                scheduleRebuild();
            }
        }, this);

        editor.getScrollingModel().addVisibleAreaListener(new VisibleAreaListener() {
            @Override
            public void visibleAreaChanged(VisibleAreaEvent e) {
                repaint();
            }
        }, this);

        editor.getCaretModel().addCaretListener(new CaretListener() {
            @Override
            public void caretPositionChanged(CaretEvent event) {
                repaint();
            }
        }, this);

        editor.getSelectionModel().addSelectionListener(new SelectionListener() {
            @Override
            public void selectionChanged(SelectionEvent e) {
                repaint();
            }
        }, this);

        editor.getFoldingModel().addListener(new FoldingListener() {
            @Override
            public void onFoldProcessingEnd() {
                scheduleRebuild();
            }
        }, this);

        MarkupModelListener markupListener = new MarkupModelListener() {
            @Override
            public void afterAdded(RangeHighlighterEx highlighter) {
                if (highlighter.getErrorStripeMarkColor(editor.getColorsScheme()) != null) repaint();
            }

            @Override
            public void afterRemoved(RangeHighlighterEx highlighter) {
                repaint();
            }

            @Override
            public void attributesChanged(RangeHighlighterEx highlighter, boolean renderersChanged, boolean fontStyleOrColorChanged) {
                if (fontStyleOrColorChanged) repaint();
            }
        };
        editor.getMarkupModel().addMarkupModelListener(this, markupListener);
        editor.getFilteredDocumentMarkupModel().addMarkupModelListener(this, markupListener);

        ApplicationManager.getApplication()
                .getMessageBus()
                .connect(this)
                .subscribe(EditorColorsManager.TOPIC, (EditorColorsListener) scheme -> {
                    dirty = true;
                    repaint();
                });

        this.settingsListener = () -> SwingUtilities.invokeLater(() -> {
            if (disposed) return;
            if (!resizing) {
                liveWidth = -1;
            }
            updatePreferredSize();
            dirty = true;
            revalidate();
            repaint();
        });
        MinimapSettings.addListener(settingsListener);

        MouseAdapter mouse = new MouseAdapter() {
            @Override
            public void mouseEntered(MouseEvent e) {
                hovered = true;
                hoverY = e.getY();
                updateHoverResizeZone(e.getX(), e.getY());
                repaint();
            }

            @Override
            public void mouseExited(MouseEvent e) {
                hovered = false;
                if (!dragging && !resizing) {
                    hoverY = -1;
                    hoverResizeZone = MinimapLayout.ResizeZone.NONE;
                    setCursor(Cursor.getPredefinedCursor(Cursor.DEFAULT_CURSOR));
                }
                repaint();
            }

            @Override
            public void mouseMoved(MouseEvent e) {
                hovered = true;
                hoverY = e.getY();
                updateHoverResizeZone(e.getX(), e.getY());
                repaint();
            }

            @Override
            public void mousePressed(MouseEvent e) {
                if (e.isPopupTrigger() || SwingUtilities.isRightMouseButton(e)) {
                    showContextMenu(e);
                    return;
                }
                if (!SwingUtilities.isLeftMouseButton(e)) return;

                MinimapLayout.ResizeZone zone = MinimapLayout.hitTestResize(
                        e.getX(), e.getY(), getWidth(), getHeight(), MinimapSettings.isRightSide()
                );
                if (zone != MinimapLayout.ResizeZone.NONE) {
                    if (e.getClickCount() >= 2) {
                        liveWidth = -1;
                        MinimapSettings.setWidth(MinimapSettings.DEFAULT_WIDTH);
                        return;
                    }
                    resizing = true;
                    activeResizeZone = zone;
                    hoverResizeZone = zone;
                    resizeStartScreenX = e.getXOnScreen();
                    resizeStartWidth = getWidth();
                    liveWidth = resizeStartWidth;
                    updateCursorForZone(zone);
                    repaint();
                    return;
                }

                MinimapLayout layout = currentLayout();
                if (layout == null) return;
                dragging = true;
                hoverY = e.getY();
                if (layout.inSlider(e.getY())) {
                    draggingSlider = true;
                    sliderGrabOffset = e.getY() - layout.sliderTop;
                } else {
                    draggingSlider = false;
                    scrollToClick(layout, e.getY());
                }
                repaint();
            }

            @Override
            public void mouseDragged(MouseEvent e) {
                if (resizing) {
                    int dx = e.getXOnScreen() - resizeStartScreenX;
                    Container parent = getParent();
                    int containerW = parent != null ? parent.getWidth() : Integer.MAX_VALUE;
                    int nextW = MinimapLayout.computeResizedWidth(
                            resizeStartWidth,
                            dx,
                            MinimapSettings.isRightSide(),
                            containerW,
                            MinimapSettings.MIN_WIDTH,
                            MinimapSettings.MAX_WIDTH,
                            MinimapSettings.MIN_EDITOR_WIDTH
                    );
                    if (nextW != liveWidth) {
                        liveWidth = nextW;
                        dirty = true;
                        updatePreferredSize();
                        if (parent != null) {
                            parent.revalidate();
                        } else {
                            revalidate();
                        }
                    }
                    repaint();
                    return;
                }

                if (!dragging) return;
                MinimapLayout layout = currentLayout();
                if (layout == null) return;
                hoverY = Math.max(0, Math.min(getHeight() - 1, e.getY()));
                if (draggingSlider) {
                    scrollToSliderTop(layout, e.getY() - sliderGrabOffset);
                } else {
                    scrollToClick(layout, e.getY());
                }
                repaint();
            }

            @Override
            public void mouseReleased(MouseEvent e) {
                if (e.isPopupTrigger()) {
                    showContextMenu(e);
                }
                if (resizing) {
                    int finalWidth = liveWidth > 0 ? liveWidth : getWidth();
                    resizing = false;
                    activeResizeZone = MinimapLayout.ResizeZone.NONE;
                    liveWidth = -1;
                    MinimapSettings.setWidth(finalWidth);
                    updateHoverResizeZone(e.getX(), e.getY());
                    repaint();
                    return;
                }
                dragging = false;
                draggingSlider = false;
                updateHoverResizeZone(e.getX(), e.getY());
                repaint();
            }

            @Override
            public void mouseWheelMoved(MouseWheelEvent e) {
                if (e.isControlDown() || e.isMetaDown()) {
                    int rotation = e.getWheelRotation();
                    if (rotation != 0) {
                        int nextScale = MinimapSettings.clampScale(MinimapSettings.getScale() + (rotation < 0 ? 1 : -1));
                        if (nextScale != MinimapSettings.getScale()) {
                            MinimapSettings.setScale(nextScale);
                        }
                    }
                    e.consume();
                    return;
                }
                int delta = e.getUnitsToScroll() * editor.getLineHeight() * 2;
                int current = editor.getScrollingModel().getVerticalScrollOffset();
                editor.getScrollingModel().scrollVertically(Math.max(0, current + delta));
            }
        };
        addMouseListener(mouse);
        addMouseMotionListener(mouse);
        addMouseWheelListener(mouse);
    }

    private void updateHoverResizeZone(int x, int y) {
        if (dragging) return;
        MinimapLayout.ResizeZone zone = MinimapLayout.hitTestResize(
                x, y, getWidth(), getHeight(), MinimapSettings.isRightSide()
        );
        hoverResizeZone = zone;
        updateCursorForZone(zone);
    }

    private void updateCursorForZone(MinimapLayout.ResizeZone zone) {
        boolean rightSide = MinimapSettings.isRightSide();
        int cursorType = switch (zone) {
            case EDGE -> rightSide ? Cursor.W_RESIZE_CURSOR : Cursor.E_RESIZE_CURSOR;
            case TOP_CORNER -> rightSide ? Cursor.NW_RESIZE_CURSOR : Cursor.NE_RESIZE_CURSOR;
            case BOTTOM_CORNER -> rightSide ? Cursor.SW_RESIZE_CURSOR : Cursor.SE_RESIZE_CURSOR;
            case NONE -> Cursor.DEFAULT_CURSOR;
        };
        setCursor(Cursor.getPredefinedCursor(cursorType));
    }

    private int resolvedWidth() {
        if (!MinimapSettings.isEnabled()) return 0;
        int desired = liveWidth > 0 ? liveWidth : MinimapSettings.getWidth();
        Container parent = getParent();
        int containerW = (parent != null && parent.getWidth() > 0) ? parent.getWidth() : Integer.MAX_VALUE;
        return MinimapSettings.clampWidth(desired, containerW);
    }

    @Override
    public Dimension getPreferredSize() {
        return new Dimension(resolvedWidth(), 0);
    }

    void updatePreferredSize() {
        int width = resolvedWidth();
        setVisible(MinimapSettings.isEnabled());
        setPreferredSize(new Dimension(width, 0));
        setMinimumSize(new Dimension(MinimapSettings.isEnabled() ? MinimapSettings.MIN_WIDTH : 0, 0));
    }

    private void scheduleRebuild() {
        if (disposed) return;
        dirty = true;
        rebuildTimer.restart();
    }

    private int totalVisualLines() {
        Document doc = editor.getDocument();
        int docLines = Math.max(1, doc.getLineCount());
        int lastLine = Math.max(0, docLines - 1);
        VisualPosition vp = editor.logicalToVisualPosition(new LogicalPosition(lastLine, 0));
        return Math.max(1, vp.line + 1);
    }

    private MinimapLayout currentLayout() {
        if (disposed || editor.isDisposed()) return null;
        int h = getHeight();
        if (h <= 0) return null;
        var scroll = editor.getScrollingModel();
        var visible = scroll.getVisibleArea();
        int contentH = editor.getContentComponent().getHeight();
        return MinimapLayout.compute(
                totalVisualLines(),
                MinimapSettings.getLineStep(),
                h,
                scroll.getVerticalScrollOffset(),
                visible.height,
                contentH,
                editor.getLineHeight()
        );
    }

    private void scrollToClick(MinimapLayout layout, int mouseY) {
        var scroll = editor.getScrollingModel();
        var visible = scroll.getVisibleArea();
        int target = layout.clickToEditorScrollY(
                mouseY, visible.height, editor.getContentComponent().getHeight(), editor.getLineHeight()
        );
        scroll.disableAnimation();
        try {
            scroll.scrollVertically(target);
        } finally {
            scroll.enableAnimation();
        }
    }

    private void scrollToSliderTop(MinimapLayout layout, int desiredTop) {
        var scroll = editor.getScrollingModel();
        var visible = scroll.getVisibleArea();
        int target = layout.sliderTopToEditorScrollY(
                desiredTop, visible.height, editor.getContentComponent().getHeight(), editor.getLineHeight()
        );
        scroll.disableAnimation();
        try {
            scroll.scrollVertically(target);
        } finally {
            scroll.enableAnimation();
        }
    }

    @Override
    protected void paintComponent(Graphics g) {
        if (disposed || editor.isDisposed()) return;
        int w = getWidth();
        int h = getHeight();
        if (w <= 0 || h <= 0) return;

        MinimapLayout layout = currentLayout();
        if (layout == null) return;

        EditorColorsScheme scheme = editor.getColorsScheme();
        Color bg = scheme.getDefaultBackground();
        Color fg = scheme.getDefaultForeground();
        boolean dark = isDark(bg);
        boolean rightSide = MinimapSettings.isRightSide();
        MinimapRaster.ScaleSpec scale = MinimapRaster.ScaleSpec.forLevel(MinimapSettings.getScale());

        Graphics2D g2 = (Graphics2D) g.create();
        try {
            double deviceScale = Math.max(1.0, Math.abs(g2.getTransform().getScaleX()));
            int renderScale = deviceScale >= 1.25 ? 2 : 1;

            ensureRaster(layout, w, h, scale, renderScale, bg, fg);

            if (cachedImage != null) {
                boolean exactMatch = Math.abs(deviceScale - renderScale) < 0.01;
                g2.setRenderingHint(
                        RenderingHints.KEY_INTERPOLATION,
                        exactMatch
                                ? RenderingHints.VALUE_INTERPOLATION_NEAREST_NEIGHBOR
                                : RenderingHints.VALUE_INTERPOLATION_BILINEAR
                );
                g2.drawImage(cachedImage, 0, 0, w, h, null);
            } else {
                g2.setColor(bg);
                g2.fillRect(0, 0, w, h);
            }

            paintSelection(g2, layout, scale, w, scheme, dark);
            paintCaretLine(g2, layout, w, scheme, fg, dark);
            paintErrorMarkers(g2, layout, w, rightSide);
            paintViewportSlider(g2, layout, w, fg, dark);
            paintHoverGuide(g2, layout, w, bg, fg, dark);

            if (MinimapSettings.isShowShadow()) {
                paintInnerShadow(g2, w, h, rightSide, dark);
            }
            paintResizeAffordance(g2, w, h, scale, bg, fg, rightSide, dark);
        } finally {
            g2.dispose();
        }
    }

    private void ensureRaster(
            MinimapLayout layout,
            int w,
            int h,
            MinimapRaster.ScaleSpec scale,
            int renderScale,
            Color mapBg,
            Color fg
    ) {
        Document doc = editor.getDocument();
        long stamp = doc.getModificationStamp();
        boolean syntax = MinimapSettings.isSyntaxColors();
        boolean renderChars = MinimapSettings.isRenderCharacters();
        int bgRgb = mapBg.getRGB();
        int fgRgb = fg.getRGB();

        if (!dirty
                && cachedImage != null
                && cacheWidth == w
                && cacheHeight == h
                && cacheFirstLine == layout.firstVisibleLine
                && cacheLastLine == layout.lastVisibleLine
                && cacheMapScrollY == layout.mapScrollY
                && cacheScaleLevel == scale.level()
                && cacheRenderScale == renderScale
                && cacheSyntaxColors == syntax
                && cacheRenderChars == renderChars
                && cacheBgRgb == bgRgb
                && cacheFgRgb == fgRgb
                && cacheStamp == stamp) {
            return;
        }

        int lineCount = doc.getLineCount();
        CharSequence chars = doc.getCharsSequence();
        int sliceCount = Math.max(0, layout.lastVisibleLine - layout.firstVisibleLine + 1);
        List<MinimapRaster.LineData> slice = new ArrayList<>(sliceCount);
        var folding = editor.getFoldingModel();
        var highlighter = syntax ? editor.getHighlighter() : null;

        int maxCols = MinimapRaster.maxColumnsForWidth(w, scale);
        int maxReadChars = Math.min(MAX_LINE_CHARS, Math.max(120, maxCols + 24));

        for (int visualLine = layout.firstVisibleLine; visualLine <= layout.lastVisibleLine; visualLine++) {
            LogicalPosition lp = editor.visualToLogicalPosition(new VisualPosition(visualLine, 0));
            if (lp.line < 0 || lp.line >= lineCount) {
                slice.add(new MinimapRaster.LineData("", List.of(), false));
                continue;
            }
            int lineStart = doc.getLineStartOffset(lp.line);
            int lineEnd = doc.getLineEndOffset(lp.line);
            int cappedEnd = Math.min(lineEnd, lineStart + maxReadChars);
            String lineText = cappedEnd > lineStart ? chars.subSequence(lineStart, cappedEnd).toString() : "";

            boolean folded = false;
            if (lineEnd > lineStart) {
                FoldRegion region = folding.getCollapsedRegionAtOffset(Math.max(lineStart, lineEnd - 1));
                if (region == null) {
                    region = folding.getCollapsedRegionAtOffset(lineEnd);
                }
                folded = region != null;
            }

            List<MinimapRaster.Span> spans = List.of();
            if (highlighter != null && cappedEnd > lineStart && !lineText.isBlank()) {
                spans = extractSpans(highlighter, lineStart, cappedEnd);
            }
            slice.add(new MinimapRaster.LineData(lineText, spans, folded));
        }

        int tabSize = editor.getSettings().getTabSize(editor.getProject());
        cachedImage = MinimapRaster.render(
                slice,
                layout.firstVisibleLine,
                w,
                h,
                scale,
                layout.mapScrollY,
                tabSize,
                mapBg,
                fg,
                syntax,
                renderChars,
                renderScale
        );
        cacheWidth = w;
        cacheHeight = h;
        cacheFirstLine = layout.firstVisibleLine;
        cacheLastLine = layout.lastVisibleLine;
        cacheMapScrollY = layout.mapScrollY;
        cacheScaleLevel = scale.level();
        cacheRenderScale = renderScale;
        cacheSyntaxColors = syntax;
        cacheRenderChars = renderChars;
        cacheBgRgb = bgRgb;
        cacheFgRgb = fgRgb;
        cacheStamp = stamp;
        dirty = false;
    }

    private static List<MinimapRaster.Span> extractSpans(
            com.intellij.openapi.editor.highlighter.EditorHighlighter highlighter,
            int lineStart,
            int lineEnd
    ) {
        List<MinimapRaster.Span> spans = new ArrayList<>();
        try {
            HighlighterIterator it = highlighter.createIterator(lineStart);
            while (!it.atEnd() && it.getStart() < lineEnd) {
                TextAttributes attrs = it.getTextAttributes();
                Color ink = attrs == null ? null : attrs.getForegroundColor();
                if (ink != null) {
                    int s = Math.max(0, it.getStart() - lineStart);
                    int e = Math.min(lineEnd - lineStart, it.getEnd() - lineStart);
                    if (e > s) {
                        spans.add(new MinimapRaster.Span(s, e, ink.getRGB()));
                    }
                }
                it.advance();
            }
        } catch (RuntimeException ignored) {
            // Fall back to default foreground while lexer catches up after edits.
        }
        return spans;
    }

    private void paintSelection(
            Graphics2D g2,
            MinimapLayout layout,
            MinimapRaster.ScaleSpec scale,
            int w,
            EditorColorsScheme scheme,
            boolean dark
    ) {
        var selection = editor.getSelectionModel();
        if (!selection.hasSelection()) return;

        VisualPosition startVp = editor.offsetToVisualPosition(selection.getSelectionStart());
        VisualPosition endVp = editor.offsetToVisualPosition(selection.getSelectionEnd());
        if (startVp.line > endVp.line || (startVp.line == endVp.line && startVp.column > endVp.column)) {
            VisualPosition tmp = startVp;
            startVp = endVp;
            endVp = tmp;
        }

        Color rawSel = scheme.getColor(EditorColors.SELECTION_BACKGROUND_COLOR);
        Color selColor = rawSel != null
                ? withAlpha(rawSel, dark ? 128 : 110)
                : (dark ? new Color(38, 79, 120, 128) : new Color(173, 214, 255, 130));
        g2.setColor(selColor);

        if (startVp.line == endVp.line) {
            int y = layout.lineToY(startVp.line);
            if (y + layout.lineStep < 0 || y >= layout.panelHeight) return;
            int x0 = MinimapRaster.PADDING_X + startVp.column * scale.charWidth();
            int x1 = Math.min(w - 2, MinimapRaster.PADDING_X + Math.max(startVp.column + 1, endVp.column) * scale.charWidth());
            if (x1 > x0) {
                g2.fillRect(x0, y, x1 - x0, Math.max(2, layout.lineStep));
            }
            return;
        }

        int y0 = Math.max(0, layout.lineToY(startVp.line));
        int y1 = Math.min(layout.panelHeight, layout.lineToY(endVp.line + 1));
        if (y1 <= y0) return;
        g2.fillRect(MinimapRaster.PADDING_X - 2, y0, Math.max(2, w - MinimapRaster.PADDING_X), Math.max(layout.lineStep, y1 - y0));
    }

    private void paintCaretLine(
            Graphics2D g2,
            MinimapLayout layout,
            int w,
            EditorColorsScheme scheme,
            Color fg,
            boolean dark
    ) {
        int caretLine = editor.getCaretModel().getVisualPosition().line;
        int y = layout.lineToY(caretLine);
        if (y + layout.lineStep < 0 || y >= layout.panelHeight) return;

        Color caretRow = scheme.getColor(EditorColors.CARET_ROW_COLOR);
        Color tint = caretRow != null ? withAlpha(caretRow, dark ? 115 : 95) : withAlpha(fg, dark ? 18 : 14);
        g2.setColor(tint);
        g2.fillRect(0, y, w, Math.max(2, layout.lineStep));

        // Crisp subtle caret marker on the outer edge (clean VS Code cue)
        g2.setColor(withAlpha(fg, dark ? 95 : 80));
        int tickX = MinimapSettings.isRightSide() ? w - 2 : 0;
        g2.fillRect(tickX, y, 2, Math.max(2, layout.lineStep));
    }

    private void paintErrorMarkers(Graphics2D g2, MinimapLayout layout, int w, boolean rightSide) {
        Document doc = editor.getDocument();
        int textLen = doc.getTextLength();
        if (textLen <= 0) return;
        paintHighlighterMarks(g2, layout, w, rightSide, textLen, editor.getMarkupModel().getAllHighlighters());
        paintHighlighterMarks(g2, layout, w, rightSide, textLen, editor.getFilteredDocumentMarkupModel().getAllHighlighters());
    }

    private void paintHighlighterMarks(
            Graphics2D g2,
            MinimapLayout layout,
            int w,
            boolean rightSide,
            int textLen,
            RangeHighlighter[] highlighters
    ) {
        if (highlighters == null || highlighters.length == 0) return;
        int drawn = 0;
        for (RangeHighlighter rh : highlighters) {
            if (drawn > 260) break;
            if (!rh.isValid()) continue;
            Color mark = rh.getErrorStripeMarkColor(editor.getColorsScheme());
            if (mark == null) continue;
            int offset = Math.max(0, Math.min(textLen, rh.getStartOffset()));
            int vLine = editor.offsetToVisualPosition(offset).line;
            if (vLine < layout.firstVisibleLine || vLine > layout.lastVisibleLine) continue;
            int y = layout.lineToY(vLine);
            if (y < 0 || y >= layout.panelHeight) continue;

            int barH = Math.max(2, layout.lineStep);
            int tickW = 5;
            int tickX = rightSide ? (w - tickW - 1) : 1;
            g2.setColor(withAlpha(mark, 215));
            g2.fillRect(tickX, y, tickW, barH);

            if (rh.getLayer() >= HighlighterLayer.WARNING) {
                g2.setColor(withAlpha(mark, 28));
                g2.fillRect(MinimapRaster.PADDING_X, y, Math.max(0, w - MinimapRaster.PADDING_X * 2), barH);
            }
            drawn++;
        }
    }

    private void paintViewportSlider(Graphics2D g2, MinimapLayout layout, int w, Color fg, boolean dark) {
        boolean mouseoverOnly = MinimapSettings.SLIDER_MOUSEOVER.equals(MinimapSettings.getShowSlider());
        if (mouseoverOnly && !hovered && !dragging) {
            return;
        }
        // Authentic VS Code translucent slider: clean flat overlay without hard borders.
        Color base = dark ? new Color(138, 138, 138) : new Color(100, 100, 100);
        int alpha;
        if (dragging) {
            alpha = dark ? 72 : 56;
        } else if (hovered && hoverResizeZone == MinimapLayout.ResizeZone.NONE) {
            alpha = dark ? 48 : 36;
        } else {
            alpha = dark ? 26 : 20;
        }
        g2.setColor(withAlpha(base, alpha));
        g2.fillRect(0, layout.sliderTop, w, layout.sliderHeight);
    }

    private void paintHoverGuide(Graphics2D g2, MinimapLayout layout, int w, Color bg, Color fg, boolean dark) {
        if (!hovered || resizing || hoverResizeZone != MinimapLayout.ResizeZone.NONE) return;
        if (hoverY < 0 || hoverY >= layout.panelHeight) return;

        int vLine = layout.yToLine(hoverY);
        int lineY = layout.lineToY(vLine);
        g2.setColor(withAlpha(fg, dark ? 18 : 14));
        g2.fillRect(0, lineY, w, Math.max(2, layout.lineStep));

        if (!MinimapSettings.isLineBadge()) return;
        LogicalPosition logical = editor.visualToLogicalPosition(new VisualPosition(vLine, 0));
        String badge = "Ln " + (logical.line + 1);
        paintFloatingPill(g2, badge, w, layout.panelHeight, hoverY, bg, fg, dark);
    }

    private void paintInnerShadow(Graphics2D g2, int w, int h, boolean rightSide, boolean dark) {
        int sw = Math.min(SHADOW_WIDTH, w);
        Color edgeColor = new Color(0, 0, 0, dark ? 78 : 32);
        Color clear = new Color(0, 0, 0, 0);
        if (rightSide) {
            g2.setPaint(new GradientPaint(0, 0, edgeColor, sw, 0, clear));
            g2.fillRect(0, 0, sw, h);
        } else {
            g2.setPaint(new GradientPaint(w, 0, edgeColor, w - sw, 0, clear));
            g2.fillRect(w - sw, 0, sw, h);
        }
    }

    private void paintResizeAffordance(
            Graphics2D g2,
            int w,
            int h,
            MinimapRaster.ScaleSpec scale,
            Color bg,
            Color fg,
            boolean rightSide,
            boolean dark
    ) {
        MinimapLayout.ResizeZone highlightZone = resizing ? activeResizeZone : hoverResizeZone;
        Color accent = resolveAccentColor(dark);

        // VS Code sash accent line along the inner edge while hovering or resizing.
        if (highlightZone != MinimapLayout.ResizeZone.NONE) {
            int sashX = rightSide ? 0 : (w - 2);
            g2.setColor(withAlpha(accent, resizing ? 220 : 155));
            g2.fillRect(sashX, 0, 2, h);
        } else {
            // Ultra-subtle hairline separating editor and minimap
            int lineX = rightSide ? 0 : (w - 1);
            g2.setColor(withAlpha(fg, dark ? 16 : 20));
            g2.drawLine(lineX, 0, lineX, h);
        }

        // Subtle permanent bottom-inner corner resize grip so users can always grab the corner.
        boolean bottomActive = highlightZone == MinimapLayout.ResizeZone.BOTTOM_CORNER;
        boolean topActive = highlightZone == MinimapLayout.ResizeZone.TOP_CORNER;

        g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
        g2.setStroke(new BasicStroke(1.2f, BasicStroke.CAP_ROUND, BasicStroke.JOIN_ROUND));

        Color bottomGripColor = bottomActive
                ? withAlpha(accent, 235)
                : withAlpha(fg, hovered ? (dark ? 115 : 95) : (dark ? 52 : 46));
        paintCornerGrip(g2, w, h, rightSide, true, bottomGripColor);

        if (topActive) {
            paintCornerGrip(g2, w, h, rightSide, false, withAlpha(accent, 235));
        }

        // While actively resizing, show a sleek temporary width + column capacity badge.
        if (resizing) {
            int cols = MinimapRaster.maxColumnsForWidth(w, scale);
            String label = w + " px · " + cols + " cols";
            int anchorY = activeResizeZone == MinimapLayout.ResizeZone.TOP_CORNER ? 22 : (h - 24);
            paintFloatingPill(g2, label, w, h, anchorY, bg, fg, dark);
        }
    }

    private static void paintCornerGrip(
            Graphics2D g2,
            int w,
            int h,
            boolean rightSide,
            boolean bottom,
            Color color
    ) {
        g2.setColor(color);
        int pad = 3;
        int[] spans = {9, 5, 1};
        for (int d : spans) {
            if (rightSide && bottom) {
                g2.drawLine(pad, h - pad - d, pad + d, h - pad);
            } else if (rightSide) {
                g2.drawLine(pad, pad + d, pad + d, pad);
            } else if (bottom) {
                g2.drawLine(w - 1 - pad, h - pad - d, w - 1 - pad - d, h - pad);
            } else {
                g2.drawLine(w - 1 - pad, pad + d, w - 1 - pad - d, pad);
            }
        }
    }

    private static void paintFloatingPill(
            Graphics2D g2,
            String text,
            int panelW,
            int panelH,
            int anchorY,
            Color bg,
            Color fg,
            boolean dark
    ) {
        g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
        g2.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING, RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
        g2.setFont(BADGE_FONT);
        FontMetrics fm = g2.getFontMetrics();
        int bw = fm.stringWidth(text) + 12;
        int bh = fm.getHeight() + 4;
        if (bw + 8 > panelW) {
            // Compact fallback when panel is very narrow
            int idx = text.indexOf('·');
            if (idx > 0) {
                text = text.substring(0, idx).trim();
                bw = fm.stringWidth(text) + 10;
            }
        }
        int bx = Math.max(4, (panelW - bw) / 2);
        int by = Math.max(4, Math.min(panelH - bh - 4, anchorY - bh / 2));

        g2.setColor(withAlpha(adjustShade(bg, dark ? 24 : -18), 240));
        g2.fillRoundRect(bx, by, bw, bh, 6, 6);
        g2.setColor(withAlpha(fg, dark ? 56 : 48));
        g2.drawRoundRect(bx, by, bw, bh, 6, 6);
        g2.setColor(withAlpha(fg, 235));
        g2.drawString(text, bx + (bw - fm.stringWidth(text)) / 2, by + fm.getAscent() + 2);
    }

    private void showContextMenu(MouseEvent e) {
        JPopupMenu menu = new JPopupMenu();

        JMenu scaleMenu = new JMenu("Scale (Ctrl+Wheel)");
        int currentScale = MinimapSettings.getScale();
        addRadio(scaleMenu, "1x (VS Code Default)", currentScale == MinimapSettings.SCALE_1X,
                () -> MinimapSettings.setScale(MinimapSettings.SCALE_1X));
        addRadio(scaleMenu, "1.5x (Medium)", currentScale == MinimapSettings.SCALE_1_5X,
                () -> MinimapSettings.setScale(MinimapSettings.SCALE_1_5X));
        addRadio(scaleMenu, "2x (Large)", currentScale == MinimapSettings.SCALE_2X,
                () -> MinimapSettings.setScale(MinimapSettings.SCALE_2X));
        addRadio(scaleMenu, "3x (Extra Large)", currentScale == MinimapSettings.SCALE_3X,
                () -> MinimapSettings.setScale(MinimapSettings.SCALE_3X));
        menu.add(scaleMenu);

        JMenu styleMenu = new JMenu("Render Style");
        addRadio(styleMenu, "Characters (VS Code)", MinimapSettings.isRenderCharacters(),
                () -> MinimapSettings.setRenderCharacters(true));
        addRadio(styleMenu, "Blocks", !MinimapSettings.isRenderCharacters(),
                () -> MinimapSettings.setRenderCharacters(false));
        menu.add(styleMenu);

        JMenu sliderMenu = new JMenu("Show Slider");
        boolean mouseover = MinimapSettings.SLIDER_MOUSEOVER.equals(MinimapSettings.getShowSlider());
        addRadio(sliderMenu, "Always", !mouseover, () -> MinimapSettings.setShowSlider(MinimapSettings.SLIDER_ALWAYS));
        addRadio(sliderMenu, "Mouseover", mouseover, () -> MinimapSettings.setShowSlider(MinimapSettings.SLIDER_MOUSEOVER));
        menu.add(sliderMenu);

        JMenu widthMenu = new JMenu("Width (" + getWidth() + " px · Drag Edge/Corner)");
        int w = MinimapSettings.getWidth();
        addRadio(widthMenu, "Compact (88 px)", w == 88, () -> MinimapSettings.setWidth(88));
        addRadio(widthMenu, "Default (124 px)", w == MinimapSettings.DEFAULT_WIDTH,
                () -> MinimapSettings.setWidth(MinimapSettings.DEFAULT_WIDTH));
        addRadio(widthMenu, "Wide (200 px)", w == 200, () -> MinimapSettings.setWidth(200));
        addRadio(widthMenu, "Extra Wide (300 px)", w == 300, () -> MinimapSettings.setWidth(300));
        widthMenu.addSeparator();
        JMenuItem resetWidth = new JMenuItem("Reset Width (Double-Click Edge)");
        resetWidth.addActionListener(ev -> MinimapSettings.setWidth(MinimapSettings.DEFAULT_WIDTH));
        widthMenu.add(resetWidth);
        menu.add(widthMenu);

        JMenu sideMenu = new JMenu("Side");
        addRadio(sideMenu, "Right", MinimapSettings.isRightSide(), () -> MinimapSettings.setRightSide(true));
        addRadio(sideMenu, "Left", !MinimapSettings.isRightSide(), () -> MinimapSettings.setRightSide(false));
        menu.add(sideMenu);

        menu.addSeparator();

        JCheckBoxMenuItem syntaxItem = new JCheckBoxMenuItem("Syntax Colors", MinimapSettings.isSyntaxColors());
        syntaxItem.addActionListener(ev -> MinimapSettings.setSyntaxColors(syntaxItem.isSelected()));
        menu.add(syntaxItem);

        JCheckBoxMenuItem shadowItem = new JCheckBoxMenuItem("Inner Drop Shadow", MinimapSettings.isShowShadow());
        shadowItem.addActionListener(ev -> MinimapSettings.setShowShadow(shadowItem.isSelected()));
        menu.add(shadowItem);

        JCheckBoxMenuItem badgeItem = new JCheckBoxMenuItem("Hover Line Number", MinimapSettings.isLineBadge());
        badgeItem.addActionListener(ev -> MinimapSettings.setLineBadge(badgeItem.isSelected()));
        menu.add(badgeItem);

        menu.addSeparator();

        JMenuItem hideItem = new JMenuItem("Hide Let Minimap");
        hideItem.addActionListener(ev -> MinimapSettings.setEnabled(false));
        menu.add(hideItem);

        menu.show(this, e.getX(), e.getY());
    }

    private static void addRadio(JMenu parent, String label, boolean selected, Runnable action) {
        JRadioButtonMenuItem item = new JRadioButtonMenuItem(label, selected);
        item.addActionListener(ev -> action.run());
        parent.add(item);
    }

    private static Color resolveAccentColor(boolean dark) {
        Color c = UIManager.getColor("Component.focusColor");
        if (c == null) c = UIManager.getColor("Focus.borderColor");
        if (c == null) c = dark ? new Color(0x007ACC) : new Color(0x0066BF);
        return c;
    }

    private static boolean isDark(Color c) {
        int lum = (2126 * c.getRed() + 7152 * c.getGreen() + 722 * c.getBlue()) / 10000;
        return lum < 128;
    }

    private static Color adjustShade(Color c, int delta) {
        int r = Math.max(0, Math.min(255, c.getRed() + delta));
        int g = Math.max(0, Math.min(255, c.getGreen() + delta));
        int b = Math.max(0, Math.min(255, c.getBlue() + delta));
        return new Color(r, g, b);
    }

    private static Color withAlpha(Color c, int alpha) {
        return new Color(c.getRed(), c.getGreen(), c.getBlue(), Math.max(0, Math.min(255, alpha)));
    }

    @Override
    public void dispose() {
        if (disposed) return;
        disposed = true;
        rebuildTimer.stop();
        MinimapSettings.removeListener(settingsListener);
        cachedImage = null;
    }

    public void shutdown() {
        Disposer.dispose(this);
    }
}
