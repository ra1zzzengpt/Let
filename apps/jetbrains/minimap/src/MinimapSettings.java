package dev.let.minimap;

import com.intellij.ide.util.PropertiesComponent;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

/** Persistent user preferences for Let Minimap shared across all open editors. */
public final class MinimapSettings {
    public static final int DEFAULT_WIDTH = 124;
    public static final int MIN_WIDTH = 56;
    public static final int MAX_WIDTH = 520;
    public static final int MIN_EDITOR_WIDTH = 160;

    public static final int SCALE_1X = 1;
    public static final int SCALE_1_5X = 2;
    public static final int SCALE_2X = 3;
    public static final int SCALE_3X = 4;

    public static final String SLIDER_ALWAYS = "always";
    public static final String SLIDER_MOUSEOVER = "mouseover";

    private static final String PREFIX = "dev.let.minimap.";
    private static final String KEY_ENABLED = PREFIX + "enabled";
    private static final String KEY_WIDTH = PREFIX + "width";
    private static final String KEY_SCALE = PREFIX + "scale";
    private static final String KEY_RENDER_CHARS = PREFIX + "renderCharacters";
    private static final String KEY_SHOW_SLIDER = PREFIX + "showSlider";
    private static final String KEY_SHOW_SHADOW = PREFIX + "showShadow";
    private static final String KEY_SYNTAX = PREFIX + "syntaxColors";
    private static final String KEY_BADGE = PREFIX + "lineBadge";
    private static final String KEY_RIGHT_SIDE = PREFIX + "rightSide";

    private static final List<Runnable> LISTENERS = new CopyOnWriteArrayList<>();

    private MinimapSettings() {}

    private static PropertiesComponent props() {
        return PropertiesComponent.getInstance();
    }

    public static boolean isEnabled() {
        return props().getBoolean(KEY_ENABLED, true);
    }

    public static void setEnabled(boolean value) {
        props().setValue(KEY_ENABLED, value, true);
        notifyListeners();
    }

    public static int getWidth() {
        int value = props().getInt(KEY_WIDTH, DEFAULT_WIDTH);
        return clampWidth(value, Integer.MAX_VALUE);
    }

    public static void setWidth(int width) {
        int clamped = clampWidth(width, Integer.MAX_VALUE);
        props().setValue(KEY_WIDTH, clamped, DEFAULT_WIDTH);
        notifyListeners();
    }

    /**
     * Clamp a desired minimap width to valid bounds while guaranteeing the host
     * editor retains at least {@link #MIN_EDITOR_WIDTH} logical pixels.
     */
    public static int clampWidth(int desiredWidth, int containerWidth) {
        int maxAllowed = MAX_WIDTH;
        if (containerWidth > 0 && containerWidth < Integer.MAX_VALUE) {
            maxAllowed = Math.max(MIN_WIDTH, Math.min(MAX_WIDTH, containerWidth - MIN_EDITOR_WIDTH));
        }
        return Math.max(MIN_WIDTH, Math.min(maxAllowed, desiredWidth));
    }

    public static int getScale() {
        int value = props().getInt(KEY_SCALE, SCALE_1X);
        return clampScale(value);
    }

    public static void setScale(int scale) {
        props().setValue(KEY_SCALE, clampScale(scale), SCALE_1X);
        notifyListeners();
    }

    public static int clampScale(int scale) {
        return Math.max(SCALE_1X, Math.min(SCALE_3X, scale));
    }

    public static int getLineStep() {
        return MinimapRaster.ScaleSpec.forLevel(getScale()).lineStep();
    }

    public static boolean isRenderCharacters() {
        return props().getBoolean(KEY_RENDER_CHARS, true);
    }

    public static void setRenderCharacters(boolean value) {
        props().setValue(KEY_RENDER_CHARS, value, true);
        notifyListeners();
    }

    public static String getShowSlider() {
        String value = props().getValue(KEY_SHOW_SLIDER, SLIDER_ALWAYS);
        return SLIDER_MOUSEOVER.equals(value) ? SLIDER_MOUSEOVER : SLIDER_ALWAYS;
    }

    public static void setShowSlider(String mode) {
        String normalized = SLIDER_MOUSEOVER.equals(mode) ? SLIDER_MOUSEOVER : SLIDER_ALWAYS;
        props().setValue(KEY_SHOW_SLIDER, normalized, SLIDER_ALWAYS);
        notifyListeners();
    }

    public static boolean isShowShadow() {
        return props().getBoolean(KEY_SHOW_SHADOW, true);
    }

    public static void setShowShadow(boolean value) {
        props().setValue(KEY_SHOW_SHADOW, value, true);
        notifyListeners();
    }

    public static boolean isSyntaxColors() {
        return props().getBoolean(KEY_SYNTAX, true);
    }

    public static void setSyntaxColors(boolean value) {
        props().setValue(KEY_SYNTAX, value, true);
        notifyListeners();
    }

    public static boolean isLineBadge() {
        return props().getBoolean(KEY_BADGE, false);
    }

    public static void setLineBadge(boolean value) {
        props().setValue(KEY_BADGE, value, false);
        notifyListeners();
    }

    public static boolean isRightSide() {
        return props().getBoolean(KEY_RIGHT_SIDE, true);
    }

    public static void setRightSide(boolean value) {
        props().setValue(KEY_RIGHT_SIDE, value, true);
        notifyListeners();
    }

    public static void addListener(Runnable listener) {
        LISTENERS.add(listener);
    }

    public static void removeListener(Runnable listener) {
        LISTENERS.remove(listener);
    }

    private static void notifyListeners() {
        for (Runnable listener : LISTENERS) {
            listener.run();
        }
    }
}
