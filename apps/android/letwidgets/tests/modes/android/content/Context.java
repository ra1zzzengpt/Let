package android.content;
public class Context {
 public static final int MODE_PRIVATE=0;
 public final SharedPreferences preferences=new SharedPreferences();
 public final android.app.NotificationManager manager=new android.app.NotificationManager();
 public SharedPreferences getSharedPreferences(String name,int mode){return preferences;}
 public <T> T getSystemService(Class<T> type){return type.cast(manager);}
 public String getPackageName(){return "local.monochrome.devwidgets";}
}