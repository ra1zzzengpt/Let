package local.monochrome.widget;

import android.app.AutomaticZenRule;
import android.app.NotificationManager;
import android.content.ComponentName;
import android.content.Context;
import android.content.SharedPreferences;
import android.net.Uri;
import android.os.Build;
import android.service.notification.Condition;
import android.service.notification.ZenPolicy;
import java.util.Map;

/** Notification suppression only: no AudioManager calls, ringer changes or volume writes. */
final class ModeController {
    private static final Uri CONDITION = Uri.parse("condition://local.monochrome.widget/dev");
    static SharedPreferences prefs(Context c) { return c.getSharedPreferences("sound_modes", Context.MODE_PRIVATE); }
    static boolean hasAccess(Context c) {
        NotificationManager n = c.getSystemService(NotificationManager.class);
        return n != null && n.isNotificationPolicyAccessGranted();
    }
    private static String ruleId(Context c, NotificationManager n) {
        String id = prefs(c).getString("rule_id", "");
        if (!id.isEmpty() && n.getAutomaticZenRule(id) != null) return id;
        for (Map.Entry<String, AutomaticZenRule> entry : n.getAutomaticZenRules().entrySet()) {
            if (CONDITION.equals(entry.getValue().getConditionId())) {
                prefs(c).edit().putString("rule_id", entry.getKey()).commit();
                return entry.getKey();
            }
        }
        return null;
    }
    private static ZenPolicy notificationPolicy() {
        ZenPolicy.Builder builder = new ZenPolicy.Builder().disallowAllSounds().hideAllVisualEffects()
            .allowAlarms(true).allowMedia(true).allowSystem(true)
            .allowCalls(ZenPolicy.PEOPLE_TYPE_ANYONE).allowRepeatCallers(true)
            .allowMessages(ZenPolicy.PEOPLE_TYPE_NONE).allowEvents(false).allowReminders(false);
        if (Build.VERSION.SDK_INT >= 30) builder.allowConversations(ZenPolicy.CONVERSATION_SENDERS_NONE);
        return builder.build();
    }
    private static void setRule(Context c, boolean enabled) {
        NotificationManager n = c.getSystemService(NotificationManager.class);
        if (Build.VERSION.SDK_INT < 29) { legacyRule(c,n,enabled); return; }
        String id = ruleId(c,n);
        if (!enabled && id == null) return;
        if (enabled) {
            if (id == null) {
                AutomaticZenRule rule = new AutomaticZenRule("LetWidgets · Code", null,
                    new ComponentName(c.getPackageName(), "local.monochrome.widget.ModeSettings"), CONDITION,
                    notificationPolicy(), NotificationManager.INTERRUPTION_FILTER_PRIORITY, true);
                id = n.addAutomaticZenRule(rule);
                if (id == null) throw new IllegalStateException("Android could not create Code mode");
                if (!prefs(c).edit().putString("rule_id",id).commit()) throw new IllegalStateException("Could not save Code mode");
            } else {
                AutomaticZenRule rule = n.getAutomaticZenRule(id);
                rule.setEnabled(true); rule.setName("LetWidgets · Code");
                rule.setZenPolicy(notificationPolicy());
                rule.setInterruptionFilter(NotificationManager.INTERRUPTION_FILTER_PRIORITY);
                if (!n.updateAutomaticZenRule(id,rule)) throw new IllegalStateException("Android could not update Code mode");
            }
        }
        n.setAutomaticZenRuleState(id,new Condition(CONDITION,enabled?"Code":"Life",enabled?Condition.STATE_TRUE:Condition.STATE_FALSE));
    }
    // Android 8–9 only expose a global policy. Save it before changing it, restore on Life.
    private static void legacyRule(Context c,NotificationManager n,boolean enabled) {
        SharedPreferences p=prefs(c);
        if (enabled) {
            if (!p.getBoolean("notification_policy_saved",false)) {
                NotificationManager.Policy old=n.getNotificationPolicy();
                int prior=p.getBoolean("dev_requested",false)?NotificationManager.INTERRUPTION_FILTER_ALL:n.getCurrentInterruptionFilter();
                if (!p.edit().putBoolean("notification_policy_saved",true).putInt("prior_categories",old.priorityCategories)
                    .putInt("prior_calls",old.priorityCallSenders).putInt("prior_messages",old.priorityMessageSenders)
                    .putInt("prior_effects",old.suppressedVisualEffects).putInt("prior_filter",prior).commit())
                    throw new IllegalStateException("Could not save notification policy");
            }
            int categories=NotificationManager.Policy.PRIORITY_CATEGORY_CALLS | NotificationManager.Policy.PRIORITY_CATEGORY_REPEAT_CALLERS;
            if(Build.VERSION.SDK_INT>=28) categories |= NotificationManager.Policy.PRIORITY_CATEGORY_ALARMS |
                NotificationManager.Policy.PRIORITY_CATEGORY_MEDIA | NotificationManager.Policy.PRIORITY_CATEGORY_SYSTEM;
            int effects=NotificationManager.Policy.SUPPRESSED_EFFECT_SCREEN_OFF | NotificationManager.Policy.SUPPRESSED_EFFECT_SCREEN_ON;
            if(Build.VERSION.SDK_INT>=28) effects |= NotificationManager.Policy.SUPPRESSED_EFFECT_FULL_SCREEN_INTENT |
                NotificationManager.Policy.SUPPRESSED_EFFECT_LIGHTS | NotificationManager.Policy.SUPPRESSED_EFFECT_PEEK |
                NotificationManager.Policy.SUPPRESSED_EFFECT_STATUS_BAR | NotificationManager.Policy.SUPPRESSED_EFFECT_BADGE |
                NotificationManager.Policy.SUPPRESSED_EFFECT_AMBIENT | NotificationManager.Policy.SUPPRESSED_EFFECT_NOTIFICATION_LIST;
            n.setNotificationPolicy(new NotificationManager.Policy(categories,NotificationManager.Policy.PRIORITY_SENDERS_ANY,
                NotificationManager.Policy.PRIORITY_SENDERS_ANY,effects));
            n.setInterruptionFilter(NotificationManager.INTERRUPTION_FILTER_PRIORITY);
        } else if(p.getBoolean("notification_policy_saved",false)) {
            n.setNotificationPolicy(new NotificationManager.Policy(p.getInt("prior_categories",0),p.getInt("prior_calls",0),
                p.getInt("prior_messages",0),p.getInt("prior_effects",0)));
            n.setInterruptionFilter(p.getInt("prior_filter",NotificationManager.INTERRUPTION_FILTER_ALL));
            if(!p.edit().putBoolean("notification_policy_saved",false).commit()) throw new IllegalStateException("Could not finish restoring notification policy");
        } else if(p.getBoolean("dev_requested",false)) n.setInterruptionFilter(NotificationManager.INTERRUPTION_FILTER_ALL);
    }
    static synchronized void apply(Context c,boolean code) {
        if(!hasAccess(c)) throw new SecurityException("Allow Do Not Disturb access first");
        setRule(c,code);
        if(!prefs(c).edit().putBoolean("dev_requested",code).commit()) throw new IllegalStateException("Could not save mode state");
    }
    /** Replace the old mute-all rule on upgrade, without activating a disabled rule. */
    static synchronized void migratePolicy(Context c) {
        if(!hasAccess(c) || prefs(c).getInt("notification_policy_version",0)>=2) return;
        try {
            NotificationManager n=c.getSystemService(NotificationManager.class);
            if(Build.VERSION.SDK_INT>=29) {
                String id=ruleId(c,n);
                if(id!=null) {
                    AutomaticZenRule rule=n.getAutomaticZenRule(id);
                    rule.setName("LetWidgets · Code");rule.setZenPolicy(notificationPolicy());
                    rule.setInterruptionFilter(NotificationManager.INTERRUPTION_FILTER_PRIORITY);
                    if(!n.updateAutomaticZenRule(id,rule)) return;
                }
            } else if(prefs(c).getBoolean("dev_requested",false)) legacyRule(c,n,true);
            prefs(c).edit().putInt("notification_policy_version",2).commit();
        } catch(RuntimeException ignored) { /* Retry after Android grants access or becomes available. */ }
    }
    static boolean devActive(Context c) {
        if(!hasAccess(c)) return false;
        try {
            NotificationManager n=c.getSystemService(NotificationManager.class);
            if(Build.VERSION.SDK_INT>=29) {
                String id=ruleId(c,n);
                if(id==null || !n.getAutomaticZenRule(id).isEnabled()) return false;
                if(Build.VERSION.SDK_INT>=35) return n.getAutomaticZenRuleState(id)==Condition.STATE_TRUE;
            }
            return prefs(c).getBoolean("dev_requested",false) && n.getCurrentInterruptionFilter()!=NotificationManager.INTERRUPTION_FILTER_ALL;
        } catch(RuntimeException e) {return false;}
    }
    static boolean lifeActive(Context c) {
        return hasAccess(c) && c.getSystemService(NotificationManager.class).getCurrentInterruptionFilter()==NotificationManager.INTERRUPTION_FILTER_ALL;
    }
    static String status(Context c) {
        if(!hasAccess(c)) return "Setup required: allow Do Not Disturb access.";
        if(devActive(c)) return "Code: notification interruptions suppressed. Audio volumes unchanged.";
        if(lifeActive(c)) return "Life: notification interruptions allowed. Audio volumes unchanged.";
        return "Another Android mode is active. Life cannot disable other apps' modes.";
    }
}
