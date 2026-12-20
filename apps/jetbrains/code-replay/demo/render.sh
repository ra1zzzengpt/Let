#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
classes=$(mktemp -d)
trap 'rm -rf "$classes"' EXIT
"${JAVA_HOME:+$JAVA_HOME/bin/}javac" --release 21 -encoding UTF-8 -d "$classes" src/TypingMovie.java src/Mp4.java src/ProjectSources.java src/Changes.java ../shared/Git.java ../shared/Sources.java demo/Demo.java
"${JAVA_HOME:+$JAVA_HOME/bin/}java" -Djava.awt.headless=true -cp "$classes" Demo demo/code-replay.mp4
"${LET_FFMPEG:-ffmpeg}" -y -v error -ss 5.9 -i demo/code-replay.mp4 -frames:v 1 -vf scale=960:-2 demo/preview.png
"${JAVA_HOME:+$JAVA_HOME/bin/}java" -Djava.awt.headless=true -cp "$classes" Demo demo/project-replay.mp4 demo
"${JAVA_HOME:+$JAVA_HOME/bin/}java" -Djava.awt.headless=true -cp "$classes" Demo demo/commit-replay.mp4 --changes
