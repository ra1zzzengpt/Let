package local.monochrome.widget;
/** Independent axes: height determines font size, width determines horizontal compression. */
final class ClockGeometry {
    static double distortion(float horizontalScale){return Math.abs(Math.log(Math.max(.001f,horizontalScale)));}
    static float textSize(float height,float fontHeightAt100) {
        return Math.max(1f,Math.max(1f,height)*100f/Math.max(1f,fontHeightAt100));
    }
    static float widthScale(float width,float textWidth) {
        return Math.max(.001f,Math.max(1f,width)/Math.max(1f,textWidth));
    }
}
