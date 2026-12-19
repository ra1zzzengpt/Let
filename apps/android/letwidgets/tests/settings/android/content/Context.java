package android.content;
import java.util.HashMap;
import java.util.Map;
public class Context {
    public static final int MODE_PRIVATE=0;
    private final Map<String,SharedPreferences> stores=new HashMap<>();
    public boolean failDeletion;
    public SharedPreferences getSharedPreferences(String name,int mode) {
        return stores.computeIfAbsent(name,key->new SharedPreferences());
    }
    public boolean deleteSharedPreferences(String name) {
        if (failDeletion) return false;
        stores.remove(name);return true;
    }
}
