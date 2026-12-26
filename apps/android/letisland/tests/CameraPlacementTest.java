package local.let.island;

public final class CameraPlacementTest {
    public static void main(String[] args) {
        assert CameraPlacement.defaultFor("Pixel 10 Pro");
        assert !CameraPlacement.defaultFor("Other phone");
        // Synthetic hole bounds, not a fixed resolution or density profile.
        for (int width : new int[]{960, 1080, 1280}) {
            for (float density : new float[]{2.625f, 3f, 3.5f}) {
                float cx = width/2f + 1, cy = 16.5f*density, r = 9*density;
                int status = Math.round(36*density);
                CameraPlacement p = CameraPlacement.align(density, width, status,
                        cx-r, cy-r, cx+r, cy+r, 0, 0);
                assert width/2 + p.x == cx;
                assert p.height == Math.round(29*density) + 2;
                assert Math.abs(p.top + p.height/2f - cy) <= .5f;
                assert p.top >= 0 && p.top < cy-r && p.top + p.height > cy+r;
                assert p.top + p.header == status;
                int minimum = Math.round(20*density);
                assert p.touchTop() == status && p.touchExtension(minimum) == minimum;
                for (int dy = -12; dy <= 20; dy++) {
                    for (int bar : new int[]{0, status, Math.round(48*density)}) {
                        CameraPlacement target = CameraPlacement.align(density, width, bar,
                                cx-r, cy-r, cx+r, cy+r, 0, dy);
                        assert target.touchTop() >= bar && target.touchTop() >= cy+r;
                        int bottom = target.top + target.height;
                        int extra = target.touchExtension(minimum);
                        assert target.touchTop() >= bottom;
                        assert extra >= 0 && extra <= minimum;
                        assert target.touchTop() + extra == Math.max(bottom, target.top + target.header + minimum);
                        if (bottom >= target.top + target.header + minimum) assert extra == 0;
                    }
                }
                CameraPlacement moved = CameraPlacement.align(density, width, 0,
                        cx-r, cy-r, cx+r, cy+r, -2, 3);
                assert moved.x == Math.round(1 - 2*density);
                assert Math.abs(moved.top + moved.height/2f - (cy + 3*density)) <= .5f;
                assert moved.top + moved.header >= cy+r;
            }
        }
        CameraPlacement hidden = CameraPlacement.align(3, 1280, 96, 0, 0, 0, 0, 0, 0);
        assert hidden.x == 0 && hidden.top == 5 && hidden.height == 98;
        CameraPlacement corner = CameraPlacement.align(3, 1280, 96, 12, 4, 65, 57, 0, -10);
        assert corner.x == 0 && corner.top == 0;
    }
}
