-- The chance of flood news on a dry day with an unusually high tide. Empty away from the sea.
ALTER TABLE area ADD COLUMN tide_chance DOUBLE PRECISION;
ALTER TABLE area ADD COLUMN tide_days DOUBLE PRECISION;
-- Load the dataset again at the next start, because these columns come from it.
UPDATE dataset SET checksum = 'reload';
