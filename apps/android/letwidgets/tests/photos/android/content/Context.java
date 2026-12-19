package android.content;
import java.io.File;
public class Context {
    private final File root;
    public Context(File root) {this.root=root;}
    public File getFilesDir() {return root;}
    public ContentResolver getContentResolver() {return new ContentResolver();}
    public SharedPreferences getSharedPreferences(String name,int mode) {return null;}
}
