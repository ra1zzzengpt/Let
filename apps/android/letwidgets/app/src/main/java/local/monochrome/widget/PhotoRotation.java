package local.monochrome.widget;

final class PhotoRotation {
    static int index(int current, int delta, int count) { return count <= 0 ? 0 : (int)Math.floorMod((long)current+delta,(long)count); }
    static boolean due(long now, long last, long interval) { return interval > 0 && (now < last || now-last >= interval); }
    static long interval(int minutes) { return minutes <= 0 ? 0 : Math.max(15L,Math.min(10080L,minutes))*60000L; }
}
