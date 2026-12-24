package com.whiteeorangee.banjir.place;

/** How much flooding to expect compared with places of the same kind. Decided in pipeline/build.py. Never call any level "safe". */
public enum Level {
    NONE,
    LOW,
    MEDIUM,
    HIGH
}
