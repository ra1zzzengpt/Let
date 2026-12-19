package android.app;
import java.util.*;import android.service.notification.Condition;
public class NotificationManager {
 public static final int INTERRUPTION_FILTER_ALL=1,INTERRUPTION_FILTER_PRIORITY=2;
 public boolean access=true,failUpdate;public int filter=1,updates,stateWrites;
 public final Map<String,AutomaticZenRule> rules=new HashMap<>();
 public Policy policy=new Policy(999,2,1,16);
 public boolean isNotificationPolicyAccessGranted(){return access;}
 public AutomaticZenRule getAutomaticZenRule(String id){return rules.get(id);}public Map<String,AutomaticZenRule> getAutomaticZenRules(){return rules;}
 public String addAutomaticZenRule(AutomaticZenRule rule){String id="rule"+rules.size();rules.put(id,rule);return id;}
 public boolean updateAutomaticZenRule(String id,AutomaticZenRule rule){updates++;if(failUpdate)return false;rules.put(id,rule);return true;}
 public void setAutomaticZenRuleState(String id,Condition condition){stateWrites++;rules.get(id).state=condition.state;filter=condition.state==1?2:1;}
 public int getAutomaticZenRuleState(String id){return rules.get(id).state;}
 public int getCurrentInterruptionFilter(){return filter;}public void setInterruptionFilter(int value){filter=value;}
 public Policy getNotificationPolicy(){return policy;}public void setNotificationPolicy(Policy p){policy=p;}
 public static class Policy {
  public static final int PRIORITY_CATEGORY_CALLS=8,PRIORITY_CATEGORY_REPEAT_CALLERS=16,PRIORITY_CATEGORY_ALARMS=32,PRIORITY_CATEGORY_MEDIA=64,PRIORITY_CATEGORY_SYSTEM=128,PRIORITY_SENDERS_ANY=0;
  public static final int SUPPRESSED_EFFECT_SCREEN_OFF=1,SUPPRESSED_EFFECT_SCREEN_ON=2,SUPPRESSED_EFFECT_FULL_SCREEN_INTENT=4,SUPPRESSED_EFFECT_LIGHTS=8,SUPPRESSED_EFFECT_PEEK=16,SUPPRESSED_EFFECT_STATUS_BAR=32,SUPPRESSED_EFFECT_BADGE=64,SUPPRESSED_EFFECT_AMBIENT=128,SUPPRESSED_EFFECT_NOTIFICATION_LIST=256;
  public final int priorityCategories,priorityCallSenders,priorityMessageSenders,suppressedVisualEffects;
  public Policy(int categories,int calls,int messages,int effects){priorityCategories=categories;priorityCallSenders=calls;priorityMessageSenders=messages;suppressedVisualEffects=effects;}
 }
}