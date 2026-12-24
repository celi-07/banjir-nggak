-- Rebuilt whenever a new dataset arrives.
CREATE TABLE dataset (
    checksum    VARCHAR(64) PRIMARY KEY,
    updated_on  DATE NOT NULL
);

CREATE TABLE area (
    id             INTEGER PRIMARY KEY,
    name           VARCHAR(80) NOT NULL,
    district       VARCHAR(80) NOT NULL,
    city           VARCHAR(80) NOT NULL,
    lat            DOUBLE PRECISION NOT NULL,
    lon            DOUBLE PRECISION NOT NULL,
    similar_areas  INTEGER NOT NULL,
    flooded_again  INTEGER NOT NULL
);

CREATE TABLE area_year (
    area_id  INTEGER NOT NULL REFERENCES area (id),
    yr       INTEGER NOT NULL,
    events   INTEGER NOT NULL,
    PRIMARY KEY (area_id, yr)
);

CREATE TABLE report (
    id          VARCHAR(40) PRIMARY KEY,
    flooded_on  DATE NOT NULL,
    lat         DOUBLE PRECISION NOT NULL,
    lon         DOUBLE PRECISION NOT NULL,
    area_id     INTEGER NOT NULL REFERENCES area (id),
    depth_cm    INTEGER,
    source      VARCHAR(20) NOT NULL,
    photo_url   VARCHAR(600),
    link_url    VARCHAR(600)
);
CREATE INDEX report_position ON report (lat, lon);
CREATE INDEX report_area ON report (area_id);

-- Sent in by visitors. Kept across dataset updates.
CREATE TABLE post (
    id          UUID PRIMARY KEY,
    url         VARCHAR(500) NOT NULL,
    platform    VARCHAR(20) NOT NULL,
    lat         DOUBLE PRECISION NOT NULL,
    lon         DOUBLE PRECISION NOT NULL,
    flooded_on  DATE NOT NULL,
    status      VARCHAR(10) NOT NULL,
    flags       INTEGER NOT NULL,
    created_at  TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT post_once UNIQUE (url)
);
CREATE INDEX post_status ON post (status, lat, lon);
