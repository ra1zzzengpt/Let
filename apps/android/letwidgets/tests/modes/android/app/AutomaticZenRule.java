package android.app;
import android.content.ComponentName;import android.net.Uri;import android.service.notification.ZenPolicy;
public class AutomaticZenRule {
 private boolean enabled;private Uri uri;public ZenPolicy policy;public ComponentName config;public String name;public int state;
 public AutomaticZenRule(String name,ComponentName owner,ComponentName config,Uri uri,ZenPolicy p,int filter,boolean enabled){this.name=name;this.config=config;this.uri=uri;this.policy=p;this.enabled=enabled;}
 public Uri getConditionId(){return uri;}public boolean isEnabled(){return enabled;}public void setEnabled(boolean v){enabled=v;}
 public void setName(String v){name=v;}public void setZenPolicy(ZenPolicy p){policy=p;}public void setInterruptionFilter(int v){}
}