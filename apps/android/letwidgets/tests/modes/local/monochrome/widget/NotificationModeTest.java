package local.monochrome.widget;
import android.content.Context;import android.app.*;import android.os.Build;import android.service.notification.*;
public class NotificationModeTest {
 static int checks;static void check(boolean value){checks++;if(!value)throw new AssertionError("Notification mode check "+checks);}
 public static void main(String[] args){
  Context c=new Context();c.manager.access=false;
  try{ModeController.apply(c,true);throw new AssertionError();}catch(SecurityException expected){}
  check(c.manager.rules.isEmpty());c.manager.access=true;ModeController.apply(c,true);
  AutomaticZenRule rule=c.manager.rules.values().iterator().next();ZenPolicy policy=rule.policy;
  check(policy.alarms&&policy.media&&policy.system&&policy.repeat);check(policy.calls==ZenPolicy.PEOPLE_TYPE_ANYONE);
  check(policy.messages==ZenPolicy.PEOPLE_TYPE_NONE&&policy.conversations==ZenPolicy.CONVERSATION_SENDERS_NONE);
  check(!policy.events&&!policy.reminders&&policy.hide);check(ModeController.devActive(c));
  check(rule.config.packageName.equals("local.monochrome.devwidgets")&&rule.config.className.equals("local.monochrome.widget.ModeSettings"));
  ModeController.apply(c,true);check(c.manager.rules.size()==1);ModeController.apply(c,false);check(rule.state==Condition.STATE_FALSE&&ModeController.lifeActive(c));
  Context migrated=new Context();ModeController.apply(migrated,true);AutomaticZenRule old=migrated.manager.rules.values().iterator().next();
  old.setEnabled(false);old.policy=new ZenPolicy.Builder().disallowAllSounds().build();int writes=migrated.manager.stateWrites;
  ModeController.migratePolicy(migrated);check(!old.isEnabled());check(old.policy.media&&old.policy.alarms);check(migrated.manager.stateWrites==writes);
  int updates=migrated.manager.updates;ModeController.migratePolicy(migrated);check(migrated.manager.updates==updates);
  Context retry=new Context();ModeController.apply(retry,true);retry.manager.failUpdate=true;ModeController.migratePolicy(retry);
  check(retry.preferences.getInt("notification_policy_version",0)==0);retry.manager.failUpdate=false;ModeController.migratePolicy(retry);check(retry.preferences.getInt("notification_policy_version",0)==2);
  Context life=new Context();ModeController.apply(life,false);check(life.manager.rules.isEmpty());
  for(int sdk:new int[]{26,28}){
   Build.VERSION.SDK_INT=sdk;Context legacy=new Context();NotificationManager.Policy original=legacy.manager.policy;
   ModeController.apply(legacy,true);check(legacy.manager.filter==NotificationManager.INTERRUPTION_FILTER_PRIORITY);
   if(sdk==28)check((legacy.manager.policy.priorityCategories&224)==224);
   ModeController.apply(legacy,true);ModeController.apply(legacy,false);
   check(legacy.manager.policy.priorityCategories==original.priorityCategories);
   check(legacy.manager.policy.priorityCallSenders==original.priorityCallSenders&&legacy.manager.policy.suppressedVisualEffects==original.suppressedVisualEffects);
   check(legacy.manager.filter==NotificationManager.INTERRUPTION_FILTER_ALL);
  }
  System.out.println("NotificationModeTest: "+checks+" checks passed (notification-only policy, repeat taps, legacy restore, upgrade migration, no AudioManager dependency)");
 }
}