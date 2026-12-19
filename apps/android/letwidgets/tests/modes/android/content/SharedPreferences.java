package android.content;
import java.util.HashMap;
import java.util.Map;
/** Minimal in-memory preferences for exercising AppSettings without an Android device. */
public class SharedPreferences {
    private final Map<String,Object> values = new HashMap<>();
    public boolean contains(String key) { return values.containsKey(key); }
    public String getString(String key,String fallback) { return (String)values.getOrDefault(key,fallback); }
    public int getInt(String key,int fallback) { return (Integer)values.getOrDefault(key,fallback); }
    public long getLong(String key,long fallback) { return (Long)values.getOrDefault(key,fallback); }
    public boolean getBoolean(String key,boolean fallback){return (Boolean)values.getOrDefault(key,fallback);}
    public Editor edit() { return new Editor(); }
    public class Editor {
        private final Map<String,Object> changes = new HashMap<>();
        public Editor putString(String key,String value) { changes.put(key,value);return this; }
        public Editor putInt(String key,int value) { changes.put(key,value);return this; }
        public Editor putLong(String key,long value) { changes.put(key,value);return this; }
        public Editor putBoolean(String key,boolean value){changes.put(key,value);return this;}
        public boolean commit() { values.putAll(changes);return true; }
    }
}
