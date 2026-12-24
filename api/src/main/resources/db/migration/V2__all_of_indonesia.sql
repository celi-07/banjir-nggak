-- Everything here is rebuilt from the dataset file at the next start.
DELETE FROM report;
DELETE FROM area_year;
DELETE FROM area;
DELETE FROM dataset;

ALTER TABLE area DROP COLUMN similar_areas;
ALTER TABLE area DROP COLUMN flooded_again;
ALTER TABLE area ALTER COLUMN district DROP NOT NULL;
ALTER TABLE area ADD COLUMN kind VARCHAR(10) NOT NULL;
ALTER TABLE area ADD COLUMN flood_level INTEGER NOT NULL;
ALTER TABLE area ADD COLUMN per_year DOUBLE PRECISION NOT NULL;
ALTER TABLE area ADD COLUMN risk_place VARCHAR(80) NOT NULL;
ALTER TABLE dataset ADD COLUMN news_until DATE NOT NULL;

-- The chance that the news reports a flood in risk_place on a day with this much rain.
CREATE TABLE area_risk (
    area_id        INTEGER NOT NULL REFERENCES area (id),
    from_mm        INTEGER NOT NULL,
    chance         DOUBLE PRECISION,
    days_per_year  DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (area_id, from_mm)
);

-- Floods from news articles. radius_m is the size of the place the article named.
CREATE TABLE news (
    flooded_on  DATE NOT NULL,
    lat         DOUBLE PRECISION NOT NULL,
    lon         DOUBLE PRECISION NOT NULL,
    radius_m    INTEGER NOT NULL,
    area_id     INTEGER NOT NULL REFERENCES area (id),
    name        VARCHAR(80) NOT NULL
);
CREATE INDEX news_position ON news (lat, lon);
CREATE INDEX news_area ON news (area_id);
