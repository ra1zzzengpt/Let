import dev.let.build.Timings;
public class Tests {
    public static void main(String[] args) {
        dev.let.build.EventTests.run();
        dev.let.build.NativeTests.run();
        var events = new Timings();
        events.start(1,"A",10,false); events.start(2,"B",20,false);
        events.issue(1,true); events.issue(2,false);
        events.stage(1,1,"compile",15); events.stage(2,1,"link",30);
        events.endStage(1,1,100); events.endStage(2,1,60);
        events.finish(1,"Failed",110);
        assert events.save().builds.size() == 1;
        assert events.snapshot(145).getFirst().duration == 125;
        events.finish(2,"Passed",150); events.finish(1,"Passed",200);
        var restored = new Timings(); restored.restore(events.save());
        var rows = restored.snapshot(155);
        assert rows.size() == 2 && rows.getFirst().warnings == 1 && rows.getFirst().errors == 0;
        assert rows.getLast().duration == 100 && rows.getLast().slowest == 85 && rows.getLast().stage.equals("compile");
        for (int i=0; i<110; i++) { events.start(i,"Build",1,false); events.finish(i,"Passed",i); }
        assert events.save().builds.size() == 100;
    }
}
