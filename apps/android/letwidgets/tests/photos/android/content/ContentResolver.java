package android.content;
import android.net.Uri;
import java.io.*;
public class ContentResolver {
    public String getType(Uri uri) {return "image/png";}
    public InputStream openInputStream(Uri uri) throws IOException {return new FileInputStream(uri.path);}
    public OutputStream openOutputStream(Uri uri,String mode) throws IOException {return new FileOutputStream(uri.path);}
}
