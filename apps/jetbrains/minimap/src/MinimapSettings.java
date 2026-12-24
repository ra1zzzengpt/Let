package dev.let.minimap;

import com.intellij.ide.util.PropertiesComponent;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

/** Persistent user preferences for Let Minimap shared across all open editors. */
public final class MinimapSettings {
    private static final String PREFIX = "dev.let.minimap.";
    private static final String KEY_ENABLED = PREFIX + "enabled";
    private static final String KEY_WIDTH = PREFIX + "width";
    private static final String KEY_LINE_STEP = PREFIX + "lineStep";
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
        int value = props().getInt(KEY_WIDTH, 112);
        return Math.max(64, Math.min(220, value));
    }

    public static void setWidth(int width) {
        props().setValue(KEY_WIDTH, Math.max(64, Math.min(220, width)), 112);
        notifyListeners();
    }

    public static int getLineStep() {
        int value = props().getInt(KEY_LINE_STEP, 3);
        return Math.max(2, Math.min(4, value));
    }

    public static void setLineStep(int step) {
        props().setValue(KEY_LINE_STEP, Math.max(2, Math.min(4, step)), 3);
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
        return props().getBoolean(KEY_BADGE, true);
    }

    public static void setLineBadge(boolean value) {
        props().setValue(KEY_BADGE, value, true);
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
