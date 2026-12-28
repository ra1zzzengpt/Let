package dev.let.minimap;

/**
 * Pure VS Code-style minimap geometry, proportional scroll math, and
 * edge/corner resize hit-testing.
 *
 * <p>Short files fit entirely inside the minimap panel; long files scroll
 * proportionally with the editor viewport so the slider travels cleanly from
 * top to bottom without clipping or sudden jumps.
 */
public final class MinimapLayout {
    public enum ResizeZone {
        NONE,
        EDGE,
        TOP_CORNER,
        BOTTOM_CORNER
    }

    public static final int RESIZE_EDGE_PX = 6;
    public static final int RESIZE_CORNER_PX = 16;

    public final int totalLines;
    public final int lineStep;
    public final int panelHeight;
    public final int contentHeight;
    public final int mapScrollY;
    public final int firstVisibleLine;
    public final int lastVisibleLine;
    public final int sliderTop;
    public final int sliderHeight;

    private MinimapLayout(
            int totalLines,
            int lineStep,
            int panelHeight,
            int contentHeight,
            int mapScrollY,
            int firstVisibleLine,
            int lastVisibleLine,
            int sliderTop,
            int sliderHeight
    ) {
        this.totalLines = totalLines;
        this.lineStep = lineStep;
        this.panelHeight = panelHeight;
        this.contentHeight = contentHeight;
        this.mapScrollY = mapScrollY;
        this.firstVisibleLine = firstVisibleLine;
        this.lastVisibleLine = lastVisibleLine;
        this.sliderTop = sliderTop;
        this.sliderHeight = sliderHeight;
    }

    public static MinimapLayout compute(
            int totalLines,
            int lineStep,
            int panelHeight,
            int editorScrollY,
            int editorViewportHeight,
            int editorContentHeight,
            int editorLineHeight
    ) {
        int lines = Math.max(1, totalLines);
        int step = Math.max(1, lineStep);
        int height = Math.max(1, panelHeight);
        int linePx = Math.max(1, editorLineHeight);
        int viewH = Math.max(linePx, editorViewportHeight);
        int contentH = Math.max(viewH, Math.max(editorContentHeight, lines * linePx));
        int mapContentH = lines * step;

        double maxEditorScroll = Math.max(0, contentH - viewH);
        double clampedScroll = Math.max(0, Math.min(editorScrollY, maxEditorScroll));
        double scrollFraction = maxEditorScroll > 0 ? clampedScroll / maxEditorScroll : 0.0;

        int maxMapScroll = Math.max(0, mapContentH - height);
        int mapScrollY = (int) Math.round(scrollFraction * maxMapScroll);

        int firstLine = Math.max(0, mapScrollY / step);
        int lastLine = Math.min(lines - 1, (mapScrollY + height) / step + 1);

        double visibleLines = Math.min(lines, (double) viewH / linePx);
        int rawSliderH = Math.max(18, (int) Math.round(visibleLines * step));
        int sliderH = Math.min(height, Math.min(Math.max(18, mapContentH), rawSliderH));

        int sliderTop;
        if (maxMapScroll > 0) {
            int maxSliderTop = Math.max(0, height - sliderH);
            sliderTop = (int) Math.round(scrollFraction * maxSliderTop);
        } else {
            double topLine = clampedScroll / linePx;
            int maxSliderTop = Math.max(0, Math.min(height, mapContentH) - sliderH);
            sliderTop = Math.max(0, Math.min(maxSliderTop, (int) Math.round(topLine * step)));
        }

        return new MinimapLayout(
                lines, step, height, mapContentH, mapScrollY,
                firstLine, lastLine, sliderTop, sliderH
        );
    }

    /**
     * Hit-test whether a pointer coordinate sits on the inner resize edge or
     * one of the two inner corner resize grips.
     */
    public static ResizeZone hitTestResize(int mouseX, int mouseY, int panelWidth, int panelHeight, boolean rightSide) {
        if (panelWidth <= 0 || panelHeight <= 0) return ResizeZone.NONE;
        if (mouseX < 0 || mouseX >= panelWidth || mouseY < 0 || mouseY >= panelHeight) return ResizeZone.NONE;

        int distFromInner = rightSide ? mouseX : (panelWidth - 1 - mouseX);
        int cornerSize = Math.min(RESIZE_CORNER_PX, Math.max(RESIZE_EDGE_PX, panelWidth / 3));

        if (distFromInner < cornerSize) {
            if (mouseY >= panelHeight - cornerSize) {
                return ResizeZone.BOTTOM_CORNER;
            }
            if (mouseY < cornerSize) {
                return ResizeZone.TOP_CORNER;
            }
        }
        if (distFromInner < RESIZE_EDGE_PX) {
            return ResizeZone.EDGE;
        }
        return ResizeZone.NONE;
    }

    /**
     * Compute clamped target width when dragging the inner edge or corner by
     * {@code deltaScreenX} pixels from {@code startWidth}.
     */
    public static int computeResizedWidth(
            int startWidth,
            int deltaScreenX,
            boolean rightSide,
            int containerWidth,
            int minWidth,
            int maxWidth,
            int minEditorWidth
    ) {
        int desired = rightSide ? (startWidth - deltaScreenX) : (startWidth + deltaScreenX);
        int effectiveMax = maxWidth;
        if (containerWidth > 0 && containerWidth < Integer.MAX_VALUE) {
            effectiveMax = Math.max(minWidth, Math.min(maxWidth, containerWidth - minEditorWidth));
        }
        return Math.max(minWidth, Math.min(effectiveMax, desired));
    }

    /** Convert a visual line index to its Y coordinate inside the panel. */
    public int lineToY(int visualLine) {
        return visualLine * lineStep - mapScrollY;
    }

    /** Convert a mouse Y inside the panel to the corresponding visual line index. */
    public int yToLine(int mouseY) {
        int clamped = Math.max(0, Math.min(panelHeight - 1, mouseY));
        int line = (clamped + mapScrollY) / lineStep;
        return Math.max(0, Math.min(totalLines - 1, line));
    }

    /** Whether a mouse Y coordinate falls inside the visible viewport slider. */
    public boolean inSlider(int mouseY) {
        return mouseY >= sliderTop && mouseY <= sliderTop + sliderHeight;
    }

    /**
     * Compute target editor scroll Y when dragging the slider so its top edge
     * sits at {@code desiredSliderTop}.
     */
    public int sliderTopToEditorScrollY(int desiredSliderTop, int editorViewportHeight, int editorContentHeight, int editorLineHeight) {
        int linePx = Math.max(1, editorLineHeight);
        int viewH = Math.max(linePx, editorViewportHeight);
        int contentH = Math.max(viewH, Math.max(editorContentHeight, totalLines * linePx));
        int maxEditorScroll = Math.max(0, contentH - viewH);
        if (maxEditorScroll == 0) return 0;

        int maxMapScroll = Math.max(0, contentHeight - panelHeight);
        if (maxMapScroll > 0) {
            int maxSliderTop = Math.max(1, panelHeight - sliderHeight);
            double fraction = Math.max(0.0, Math.min(1.0, (double) desiredSliderTop / maxSliderTop));
            return (int) Math.round(fraction * maxEditorScroll);
        }
        int clampedTop = Math.max(0, Math.min(Math.max(0, contentHeight - sliderHeight), desiredSliderTop));
        double targetLine = (double) clampedTop / lineStep;
        return (int) Math.max(0, Math.min(maxEditorScroll, Math.round(targetLine * linePx)));
    }

    /**
     * Compute target editor scroll Y to center a clicked minimap Y position in the viewport.
     */
    public int clickToEditorScrollY(int mouseY, int editorViewportHeight, int editorContentHeight, int editorLineHeight) {
        int targetLine = yToLine(mouseY);
        int linePx = Math.max(1, editorLineHeight);
        int viewH = Math.max(linePx, editorViewportHeight);
        int contentH = Math.max(viewH, Math.max(editorContentHeight, totalLines * linePx));
        int maxEditorScroll = Math.max(0, contentH - viewH);
        int targetY = targetLine * linePx - viewH / 2 + linePx / 2;
        return Math.max(0, Math.min(maxEditorScroll, targetY));
    }
}
