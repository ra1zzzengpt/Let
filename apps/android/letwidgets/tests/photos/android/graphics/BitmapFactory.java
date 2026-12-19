package android.graphics;
import java.io.File;
import javax.imageio.ImageIO;
/** Only validates fixture dimensions; does not emulate Android rendering. */
public class BitmapFactory {
    public static class Options {public boolean inJustDecodeBounds;public int outWidth=-1,outHeight=-1;}
    public static Object decodeFile(String path,Options options) {
        try {java.awt.image.BufferedImage image=ImageIO.read(new File(path));if(image!=null){options.outWidth=image.getWidth();options.outHeight=image.getHeight();}}catch(Exception ignored){}
        return null;
    }
}
