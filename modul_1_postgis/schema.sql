-- ============================================================================
-- Modul 1 — Baze de Date Spațiale (PostGIS) pentru PropScore GIS (Timișoara)
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS postgis;

-- 1. Limite Administrative (Județul Timiș din counties.gpkg + UAT Timișoara din OSM PBF)
CREATE TABLE IF NOT EXISTS admin_boundaries (
    id SERIAL PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    admin_type VARCHAR(40) NOT NULL, -- 'county' sau 'municipality'
    mnemonic VARCHAR(10),
    region VARCHAR(80),
    area_sqkm NUMERIC(10, 3),
    geom GEOMETRY(MultiPolygon, 4326) NOT NULL,
    CONSTRAINT uq_admin_boundary UNIQUE (name, admin_type)
);

-- 2. Cartierele din Municipiul Timișoara
CREATE TABLE IF NOT EXISTS neighborhoods (
    id SERIAL PRIMARY KEY,
    name VARCHAR(120) NOT NULL UNIQUE,
    source_type VARCHAR(40) NOT NULL DEFAULT 'osm_voronoi',
    center_lat DOUBLE PRECISION,
    center_lon DOUBLE PRECISION,
    area_sqkm NUMERIC(8, 3),
    geom GEOMETRY(MultiPolygon, 4326) NOT NULL
);

-- 3. Puncte de Interes (școli, parcuri, stații de transport public)
CREATE TABLE IF NOT EXISTS points_of_interest (
    id SERIAL PRIMARY KEY,
    osm_id BIGINT,
    osm_type VARCHAR(16),            -- 'node' sau 'way'
    name VARCHAR(200),
    category VARCHAR(40) NOT NULL,   -- 'school', 'park', 'transit'
    subcategory VARCHAR(80),         -- 'school', 'kindergarten', 'university', 'park', 'tram_stop', 'bus_stop'
    area_sqm NUMERIC(12, 2),         -- suprafața pt. parcuri extrase din poligoane OSM
    geom GEOMETRY(Point, 4326) NOT NULL
);

-- 4. Oferte Imobiliare (apartamente, garsoniere și case/vile reale în Timișoara)
CREATE TABLE IF NOT EXISTS real_estate_listings (
    id SERIAL PRIMARY KEY,
    external_id BIGINT UNIQUE,
    title VARCHAR(300) NOT NULL,
    property_type VARCHAR(40) NOT NULL DEFAULT 'apartment',
    subcategory VARCHAR(80),
    price_eur NUMERIC(12, 2) NOT NULL CHECK (price_eur > 0),
    area_sqm NUMERIC(8, 2) NOT NULL CHECK (area_sqm > 0),
    price_per_sqm NUMERIC(10, 2) GENERATED ALWAYS AS (ROUND(price_eur / area_sqm, 2)) STORED,
    rooms SMALLINT NOT NULL CHECK (rooms >= 1),
    floor SMALLINT,
    year_built SMALLINT,
    source_area VARCHAR(120),
    url TEXT,
    neighborhood_id INTEGER REFERENCES neighborhoods(id) ON DELETE SET NULL,
    geom GEOMETRY(Point, 4326) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- Indecși Spațiali GIST (pentru Intersecții, Buffere și Distance Joins rapide)
-- ============================================================================

CREATE INDEX IF NOT EXISTS idx_admin_boundaries_geom
    ON admin_boundaries USING GIST (geom);

CREATE INDEX IF NOT EXISTS idx_neighborhoods_geom
    ON neighborhoods USING GIST (geom);

CREATE INDEX IF NOT EXISTS idx_poi_geom
    ON points_of_interest USING GIST (geom);

-- Index GIST pe geography (metri reali pe sferoid WGS84) pentru ST_DWithin & KNN <->
CREATE INDEX IF NOT EXISTS idx_poi_geog
    ON points_of_interest USING GIST ((geom::geography));

CREATE INDEX IF NOT EXISTS idx_poi_category
    ON points_of_interest (category);

CREATE INDEX IF NOT EXISTS idx_listings_geom
    ON real_estate_listings USING GIST (geom);

CREATE INDEX IF NOT EXISTS idx_listings_geog
    ON real_estate_listings USING GIST ((geom::geography));

CREATE INDEX IF NOT EXISTS idx_listings_neighborhood_id
    ON real_estate_listings (neighborhood_id);
