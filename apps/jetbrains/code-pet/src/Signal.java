package dev.let.codepet;

/** No project, process or commit data crosses into the animation layer. */
public enum Signal {
    BUILDING(Kind.BUILD, Mood.BUSY), BUILT(Kind.BUILD, Mood.HAPPY), BUILD_FAILED(Kind.BUILD, Mood.SAD),
    RUN(Kind.RUN, Mood.BUSY), DEBUG(Kind.DEBUG, Mood.BUSY),
    EXIT_OK(Kind.RUN, Mood.HAPPY), EXIT_ERROR(Kind.RUN, Mood.SAD),
    COMMITTED(Kind.COMMIT, Mood.HAPPY), COMMIT_FAILED(Kind.COMMIT, Mood.SAD);

    enum Kind { BUILD, RUN, DEBUG, COMMIT }
    enum Mood { BUSY, HAPPY, SAD }
    final Kind kind;
    final Mood mood;
    Signal(Kind kind, Mood mood) { this.kind = kind; this.mood = mood; }
}
