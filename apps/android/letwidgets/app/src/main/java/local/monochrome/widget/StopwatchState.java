package local.monochrome.widget;

/** Elapsed time is monotonic and includes sleep. A paused clock retains sub-second precision. */
final class StopwatchState {
    long elapsed,started=-1,lastLap;
    int laps;
    boolean running(){return started>=0;}
    long value(long now){return elapsed+(running()?Math.max(0,now-started):0);}
    void toggle(long now){
        if(running()){elapsed=value(now);started=-1;}else started=now;
    }
    void lap(long now){if(running()){lastLap=value(now);laps++;}}
    void reset(){elapsed=0;started=-1;lastLap=0;laps=0;}
}
