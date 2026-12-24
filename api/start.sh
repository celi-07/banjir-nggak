#!/bin/sh
# Starts the API in the container. "prepare" is used once, while the image is built.
export DATA_DIR=/app/data
FLAGS="-XX:MaxRAMPercentage=50 -XX:+UseSerialGC -XX:TieredStopAtLevel=1 -Xss512k"
OPTIONS="MODE=PostgreSQL;DATABASE_TO_LOWER=TRUE"

if [ "$1" = prepare ]; then
  export DATABASE_URL="jdbc:h2:file:/app/db/banjir;$OPTIONS;RETENTION_TIME=0;DEFRAG_ALWAYS=TRUE"
  java $FLAGS -XX:ArchiveClassesAtExit=/app/classes.jsa -jar app.jar > /tmp/log 2>&1 &
  until grep -q "Started BanjirNggakApplication" /tmp/log; do
    kill -0 $! 2>/dev/null || { cat /tmp/log; exit 1; }
    sleep 1
  done
  kill $!
  wait $!
  ls -la /app/db /app/classes.jsa
  exit 0
fi

# Only /tmp is certain to be writable. The built-in database is lost when the container stops, so it takes no posts.
if [ -z "$DATABASE_URL" ]; then
  export POSTS_OPEN=false
  cp /app/db/banjir.mv.db /tmp/banjir.mv.db
  export DATABASE_URL="jdbc:h2:file:/tmp/banjir;$OPTIONS"
fi
exec java $FLAGS -XX:SharedArchiveFile=/app/classes.jsa -jar app.jar
