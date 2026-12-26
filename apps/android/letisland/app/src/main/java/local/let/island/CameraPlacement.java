package local.let.island;

/** Portrait display coordinates in pixels. Keep rounding out of the camera centre calculation. */
final class CameraPlacement {
    final int x, top, height, header;

    private CameraPlacement(int x, int top, int height, int header) {
        this.x = x;
        this.top = top;
        this.height = height;
        this.header = header;
    }

    // Only extend the centre of a collapsed pill. Count the part already below the
    // system bar so lowering the pill never pushes the touch target into app content.
    int touchTop() { return top + Math.max(header, height); }
    int touchExtension(int minimum) {
        return Math.max(0, minimum - Math.max(0, height - header));
    }

    static boolean defaultFor(String model) {
        return "Pixel 10 Pro".equalsIgnoreCase(model);
    }

    static CameraPlacement align(float density, int screenWidth, int statusHeight,
                                 float left, float top, float right, float bottom,
                                 int dx, int dy) {
        float cx = (left + right) / 2, cy = (top + bottom) / 2;
        // Reject corner cameras, wide notches and paths spanning several edges. If the
        // system hides the cutout, use a centred pill near the edge, not below the bar.
        if (right <= left || bottom <= top || right - left > 48*density || bottom > 56*density
                || Math.abs(cx - screenWidth/2f) > 24*density) {
            cx = screenWidth/2f;
            cy = 18*density;
            bottom = 32*density;
        }
        // Leave a narrow gap above the pill and adapt its height for shallow cutouts.
        int height = Math.round(Math.max(24*density, Math.min(32*density, 2*(cy - 2*density))));
        height += 2; // One extra screen pixel on each side of the lens, independent of density.
        int y = Math.max(0, Math.round(cy - height/2f + dy*density));
        int x = Math.round(cx - screenWidth/2f + dx*density);
        // The expanded card grows down from the same top edge. Keep its text below
        // both the lens and the system icons, even when the status bar is hidden.
        int header = Math.max(0, Math.max(statusHeight, (int)Math.ceil(bottom)) - y);
        return new CameraPlacement(x, y, height, header);
    }
}
