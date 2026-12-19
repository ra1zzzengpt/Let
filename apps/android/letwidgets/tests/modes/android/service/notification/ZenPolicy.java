package android.service.notification;
public class ZenPolicy {
 public static final int PEOPLE_TYPE_ANYONE=1,PEOPLE_TYPE_NONE=4,CONVERSATION_SENDERS_NONE=3;
 public boolean alarms,media,system,repeat,events,reminders,hide;
 public int calls,messages,conversations;
 public static class Builder {
  private final ZenPolicy p=new ZenPolicy();
  public Builder disallowAllSounds(){p.calls=PEOPLE_TYPE_NONE;p.messages=PEOPLE_TYPE_NONE;return this;}
  public Builder hideAllVisualEffects(){p.hide=true;return this;}
  public Builder allowAlarms(boolean v){p.alarms=v;return this;}public Builder allowMedia(boolean v){p.media=v;return this;}
  public Builder allowSystem(boolean v){p.system=v;return this;}public Builder allowRepeatCallers(boolean v){p.repeat=v;return this;}
  public Builder allowEvents(boolean v){p.events=v;return this;}public Builder allowReminders(boolean v){p.reminders=v;return this;}
  public Builder allowCalls(int v){p.calls=v;return this;}public Builder allowMessages(int v){p.messages=v;return this;}
  public Builder allowConversations(int v){p.conversations=v;return this;}public ZenPolicy build(){return p;}
 }
}