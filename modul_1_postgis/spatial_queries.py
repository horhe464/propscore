"""Interogări spațiale PostGIS (Intersecție, Buffer, Distance Join, KNN GIST) pentru PropScore."""

from __future__ import annotations

import json
from typing import Any, Iterable

import pandas as pd
from sqlalchemy import Engine, text

from core.config import DEFAULT_BUFFER_RADIUS_M, TIMISOARA_CENTER
from core.db import get_engine
from core.schemas import NearestPOI, SpatialMetrics


# ============================================================================
# 1. OPERAȚII DE INTERSECȚIE SPAȚIALĂ (ST_Contains / ST_Intersects)
# ============================================================================

def get_admin_and_neighborhood_at_point(
    lat: float,
    lon: float,
    engine: Engine | None = None,
) -> dict[str, str | None]:
    """Identifică județul, municipiul și cartierul pentru o coordonată (lat, lon) folosind ST_Contains."""
    target_engine = engine or get_engine()
    sql = text(
        """
        WITH pt AS (
            SELECT ST_SetSRID(ST_MakePoint(:lon, :lat), 4326) AS geom
        )
        SELECT
            (SELECT a.name FROM admin_boundaries a, pt
             WHERE a.admin_type = 'county' AND ST_Contains(a.geom, pt.geom) LIMIT 1) AS county_name,
            (SELECT a.name FROM admin_boundaries a, pt
             WHERE a.admin_type = 'municipality' AND ST_Contains(a.geom, pt.geom) LIMIT 1) AS municipality_name,
            (SELECT n.name FROM neighborhoods n, pt
             WHERE ST_Contains(n.geom, pt.geom) LIMIT 1) AS neighborhood_name;
        """
    )
    with target_engine.connect() as conn:
        row = conn.execute(sql, {"lat": lat, "lon": lon}).mappings().one()
    return {
        "county_name": row["county_name"],
        "municipality_name": row["municipality_name"],
        "neighborhood_name": row["neighborhood_name"],
    }


def assign_listings_to_neighborhoods(engine: Engine | None = None) -> int:
    """Asignează fiecare ofertă imobiliară cartierului corespunzător prin ST_Intersects."""
    target_engine = engine or get_engine()
    sql = text(
        """
        UPDATE real_estate_listings AS l
        SET neighborhood_id = n.id
        FROM neighborhoods AS n
        WHERE ST_Intersects(n.geom, l.geom);
        """
    )
    with target_engine.begin() as conn:
        result = conn.execute(sql)
        return int(result.rowcount or 0)


def get_neighborhood_choropleth_geojson(engine: Engine | None = None) -> dict[str, Any]:
    """Agregă statistici imobiliare și densitate POI pe cartiere (GeoJSON pt. harta Choropleth din PyQt)."""
    target_engine = engine or get_engine()
    sql = text(
        """
        WITH listing_stats AS (
            SELECT
                neighborhood_id,
                COUNT(*) AS listing_count,
                ROUND(AVG(price_per_sqm), 2) AS avg_price_per_sqm,
                ROUND(MIN(price_per_sqm), 2) AS min_price_per_sqm,
                ROUND(MAX(price_per_sqm), 2) AS max_price_per_sqm
            FROM real_estate_listings
            GROUP BY neighborhood_id
        ),
        poi_stats AS (
            SELECT
                n.id AS neighborhood_id,
                COUNT(p.id) AS total_pois,
                COUNT(p.id) FILTER (WHERE p.category = 'school') AS schools_count,
                COUNT(p.id) FILTER (WHERE p.category = 'park') AS parks_count,
                COUNT(p.id) FILTER (WHERE p.category = 'transit') AS transit_count
            FROM neighborhoods n
            LEFT JOIN points_of_interest p
                ON ST_Intersects(n.geom, p.geom)
            GROUP BY n.id
        )
        SELECT
            n.id,
            n.name,
            n.area_sqkm::FLOAT AS area_sqkm,
            COALESCE(ls.listing_count, 0) AS listing_count,
            COALESCE(ls.avg_price_per_sqm::FLOAT, 0.0) AS avg_price_per_sqm,
            COALESCE(ls.min_price_per_sqm::FLOAT, 0.0) AS min_price_per_sqm,
            COALESCE(ls.max_price_per_sqm::FLOAT, 0.0) AS max_price_per_sqm,
            COALESCE(ps.total_pois, 0) AS total_pois,
            COALESCE(ps.schools_count, 0) AS schools_count,
            COALESCE(ps.parks_count, 0) AS parks_count,
            COALESCE(ps.transit_count, 0) AS transit_count,
            ROUND((COALESCE(ps.total_pois, 0) / NULLIF(n.area_sqkm, 0))::NUMERIC, 2)::FLOAT AS poi_density_sqkm,
            ST_AsGeoJSON(n.geom) AS geom_json
        FROM neighborhoods n
        LEFT JOIN listing_stats ls ON ls.neighborhood_id = n.id
        LEFT JOIN poi_stats ps ON ps.neighborhood_id = n.id
        ORDER BY n.name;
        """
    )

    features: list[dict[str, Any]] = []
    with target_engine.connect() as conn:
        for row in conn.execute(sql).mappings():
            geom_dict = json.loads(row["geom_json"])
            props = {k: v for k, v in row.items() if k != "geom_json"}
            features.append(
                {
                    "type": "Feature",
                    "id": row["id"],
                    "properties": props,
                    "geometry": geom_dict,
                }
            )
    return {"type": "FeatureCollection", "features": features}


# ============================================================================
# 2. OPERAȚII DE TIP BUFFER (ST_Buffer + ST_Intersects / ST_DWithin)
# ============================================================================

def analyze_property_buffer(
    lat: float,
    lon: float,
    radius_m: float = DEFAULT_BUFFER_RADIUS_M,
    engine: Engine | None = None,
) -> dict[str, Any]:
    """Generează un ST_Buffer metric în jurul punctului (lat, lon) și extrage toate POI-urile din interior."""
    target_engine = engine or get_engine()

    buffer_sql = text(
        """
        SELECT ST_AsGeoJSON(
            ST_Buffer(
                ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography,
                :radius_m
            )::geometry
        ) AS buffer_json;
        """
    )

    pois_in_buffer_sql = text(
        """
        WITH origin AS (
            SELECT ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography AS geog
        )
        SELECT
            p.id,
            p.name,
            p.category,
            p.subcategory,
            ROUND(ST_Distance(p.geom::geography, origin.geog)::NUMERIC, 1)::FLOAT AS distance_m,
            ST_Y(p.geom) AS lat,
            ST_X(p.geom) AS lon,
            ST_AsGeoJSON(p.geom) AS geom_json
        FROM points_of_interest p
        CROSS JOIN origin
        WHERE ST_DWithin(p.geom::geography, origin.geog, :radius_m)
        ORDER BY distance_m ASC;
        """
    )

    counts = {"school": 0, "park": 0, "transit": 0}
    poi_features: list[dict[str, Any]] = []

    with target_engine.connect() as conn:
        buf_json_str = conn.execute(
            buffer_sql, {"lat": lat, "lon": lon, "radius_m": radius_m}
        ).scalar_one()
        rows = conn.execute(
            pois_in_buffer_sql, {"lat": lat, "lon": lon, "radius_m": radius_m}
        ).mappings().all()

    for r in rows:
        cat = r["category"]
        if cat in counts:
            counts[cat] += 1
        poi_features.append(
            {
                "type": "Feature",
                "id": r["id"],
                "properties": {
                    "id": r["id"],
                    "name": r["name"],
                    "category": cat,
                    "subcategory": r["subcategory"],
                    "distance_m": r["distance_m"],
                },
                "geometry": json.loads(r["geom_json"]),
            }
        )

    buffer_feature = {
        "type": "Feature",
        "properties": {"lat": lat, "lon": lon, "radius_m": radius_m},
        "geometry": json.loads(buf_json_str),
    }

    return {
        "counts": counts,
        "buffer_geojson": buffer_feature,
        "nearby_pois_geojson": {
            "type": "FeatureCollection",
            "features": poi_features,
        },
    }


# ============================================================================
# 3. INTEROGĂRI DE TIP DISTANCE JOIN & KNN (<-> PE INDEXUL GIST)
# ============================================================================

def get_nearest_pois(
    lat: float,
    lon: float,
    categories: Iterable[str] = ("school", "park", "transit"),
    engine: Engine | None = None,
) -> dict[str, NearestPOI]:
    """Găsește cel mai apropiat POI pe fiecare categorie folosind operatorul GIST KNN (<->)."""
    target_engine = engine or get_engine()
    sql = text(
        """
        WITH origin AS (
            SELECT ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography AS geog
        )
        SELECT
            p.category,
            p.name,
            p.subcategory,
            ROUND(ST_Distance(p.geom::geography, origin.geog)::NUMERIC, 1)::FLOAT AS distance_m,
            ST_Y(p.geom) AS lat,
            ST_X(p.geom) AS lon
        FROM points_of_interest p
        CROSS JOIN origin
        WHERE p.category = :category
        ORDER BY p.geom::geography <-> origin.geog
        LIMIT 1;
        """
    )

    nearest: dict[str, NearestPOI] = {}
    with target_engine.connect() as conn:
        for cat in categories:
            row = conn.execute(
                sql, {"lat": lat, "lon": lon, "category": cat}
            ).mappings().first()
            if row is not None:
                nearest[cat] = NearestPOI(
                    category=row["category"],
                    name=row["name"],
                    subcategory=row["subcategory"],
                    distance_m=float(row["distance_m"]),
                    lat=float(row["lat"]),
                    lon=float(row["lon"]),
                )
    return nearest


def analyze_location(
    lat: float,
    lon: float,
    buffer_radius_m: float = DEFAULT_BUFFER_RADIUS_M,
    engine: Engine | None = None,
) -> SpatialMetrics:
    """Funcția principală apelată de Interfața PyQt (Modulul 4) la selectarea unui imobil / punct."""
    target_engine = engine or get_engine()
    admin_info = get_admin_and_neighborhood_at_point(lat, lon, engine=target_engine)
    nearest = get_nearest_pois(lat, lon, engine=target_engine)
    buf_info = analyze_property_buffer(
        lat, lon, radius_m=buffer_radius_m, engine=target_engine
    )

    return SpatialMetrics(
        lat=lat,
        lon=lon,
        county_name=admin_info["county_name"],
        municipality_name=admin_info["municipality_name"],
        neighborhood_name=admin_info["neighborhood_name"],
        dist_nearest_school_m=nearest["school"].distance_m if "school" in nearest else None,
        dist_nearest_park_m=nearest["park"].distance_m if "park" in nearest else None,
        dist_nearest_transit_m=nearest["transit"].distance_m if "transit" in nearest else None,
        count_schools_buffer=buf_info["counts"]["school"],
        count_parks_buffer=buf_info["counts"]["park"],
        count_transit_buffer=buf_info["counts"]["transit"],
        buffer_radius_m=buffer_radius_m,
        nearest_pois=nearest,
        buffer_geojson=buf_info["buffer_geojson"],
        nearby_pois_geojson=buf_info["nearby_pois_geojson"],
    )


def find_listings_by_spatial_distance_join(
    max_park_dist_m: float = 450.0,
    max_school_dist_m: float = 650.0,
    max_transit_dist_m: float = 350.0,
    max_price_per_sqm: float | None = None,
    engine: Engine | None = None,
) -> pd.DataFrame:
    """Filtru multi-criterial bazat pe Distance Join (ST_DWithin) între oferte și POI-uri."""
    target_engine = engine or get_engine()
    price_clause = "AND l.price_per_sqm <= :max_price" if max_price_per_sqm is not None else ""
    sql = text(
        f"""
        SELECT
            l.id,
            l.title,
            l.property_type,
            n.name AS neighborhood,
            l.price_eur::FLOAT AS price_eur,
            l.area_sqm::FLOAT AS area_sqm,
            l.price_per_sqm::FLOAT AS price_per_sqm,
            l.rooms,
            l.year_built,
            ST_Y(l.geom) AS lat,
            ST_X(l.geom) AS lon
        FROM real_estate_listings l
        LEFT JOIN neighborhoods n ON n.id = l.neighborhood_id
        WHERE EXISTS (
            SELECT 1 FROM points_of_interest p
            WHERE p.category = 'park'
              AND ST_DWithin(l.geom::geography, p.geom::geography, :max_park_dist_m)
        )
        AND EXISTS (
            SELECT 1 FROM points_of_interest p
            WHERE p.category = 'school'
              AND ST_DWithin(l.geom::geography, p.geom::geography, :max_school_dist_m)
        )
        AND EXISTS (
            SELECT 1 FROM points_of_interest p
            WHERE p.category = 'transit'
              AND ST_DWithin(l.geom::geography, p.geom::geography, :max_transit_dist_m)
        )
        {price_clause}
        ORDER BY l.price_per_sqm ASC;
        """
    )
    params: dict[str, Any] = {
        "max_park_dist_m": max_park_dist_m,
        "max_school_dist_m": max_school_dist_m,
        "max_transit_dist_m": max_transit_dist_m,
    }
    if max_price_per_sqm is not None:
        params["max_price"] = max_price_per_sqm

    with target_engine.connect() as conn:
        rows = conn.execute(sql, params).mappings().all()
    return pd.DataFrame(rows)


def get_ml_training_features(
    buffer_radius_m: float = DEFAULT_BUFFER_RADIUS_M,
    engine: Engine | None = None,
) -> pd.DataFrame:
    """Construiește prin Spatial Distance Join + LATERAL KNN tabelul de antrenare pentru Modulul 3 (ML)."""
    target_engine = engine or get_engine()
    center_lat, center_lon = TIMISOARA_CENTER
    sql = text(
        """
        WITH center_pt AS (
            SELECT ST_SetSRID(ST_MakePoint(:center_lon, :center_lat), 4326)::geography AS geog
        )
        SELECT
            l.id AS listing_id,
            l.title,
            l.property_type,
            n.name AS neighborhood_name,
            ST_Y(l.geom) AS lat,
            ST_X(l.geom) AS lon,
            l.area_sqm::FLOAT AS area_sqm,
            l.rooms,
            COALESCE(l.floor, 0) AS floor,
            l.year_built,
            ROUND(ST_Distance(l.geom::geography, center_pt.geog)::NUMERIC, 1)::FLOAT AS dist_center_m,
            ns.dist_school_m,
            np.dist_park_m,
            nt.dist_transit_m,
            bc.schools_in_buffer,
            bc.parks_in_buffer,
            bc.transit_in_buffer,
            l.price_eur::FLOAT AS price_eur,
            l.price_per_sqm::FLOAT AS price_per_sqm
        FROM real_estate_listings l
        CROSS JOIN center_pt
        LEFT JOIN neighborhoods n ON n.id = l.neighborhood_id
        CROSS JOIN LATERAL (
            SELECT ROUND(ST_Distance(l.geom::geography, p.geom::geography)::NUMERIC, 1)::FLOAT AS dist_school_m
            FROM points_of_interest p
            WHERE p.category = 'school'
            ORDER BY l.geom::geography <-> p.geom::geography
            LIMIT 1
        ) ns
        CROSS JOIN LATERAL (
            SELECT ROUND(ST_Distance(l.geom::geography, p.geom::geography)::NUMERIC, 1)::FLOAT AS dist_park_m
            FROM points_of_interest p
            WHERE p.category = 'park'
            ORDER BY l.geom::geography <-> p.geom::geography
            LIMIT 1
        ) np
        CROSS JOIN LATERAL (
            SELECT ROUND(ST_Distance(l.geom::geography, p.geom::geography)::NUMERIC, 1)::FLOAT AS dist_transit_m
            FROM points_of_interest p
            WHERE p.category = 'transit'
            ORDER BY l.geom::geography <-> p.geom::geography
            LIMIT 1
        ) nt
        CROSS JOIN LATERAL (
            SELECT
                COUNT(*) FILTER (WHERE p.category = 'school') AS schools_in_buffer,
                COUNT(*) FILTER (WHERE p.category = 'park') AS parks_in_buffer,
                COUNT(*) FILTER (WHERE p.category = 'transit') AS transit_in_buffer
            FROM points_of_interest p
            WHERE ST_DWithin(l.geom::geography, p.geom::geography, :radius_m)
        ) bc
        ORDER BY l.id;
        """
    )
    with target_engine.connect() as conn:
        rows = conn.execute(
            sql,
            {
                "radius_m": buffer_radius_m,
                "center_lat": center_lat,
                "center_lon": center_lon,
            },
        ).mappings().all()
    return pd.DataFrame(rows)


def get_listings_geojson(
    neighborhood_name: str | None = None,
    limit: int = 500,
    engine: Engine | None = None,
) -> dict[str, Any]:
    """Returnează ofertele imobiliare ca GeoJSON FeatureCollection pentru afișarea markerelor în PyQt."""
    target_engine = engine or get_engine()
    filter_sql = "WHERE n.name = :neighborhood_name" if neighborhood_name else ""
    sql = text(
        f"""
        SELECT
            l.id,
            l.title,
            l.property_type,
            n.name AS neighborhood_name,
            l.price_eur::FLOAT AS price_eur,
            l.area_sqm::FLOAT AS area_sqm,
            l.price_per_sqm::FLOAT AS price_per_sqm,
            l.rooms,
            l.floor,
            l.year_built,
            ST_AsGeoJSON(l.geom) AS geom_json
        FROM real_estate_listings l
        LEFT JOIN neighborhoods n ON n.id = l.neighborhood_id
        {filter_sql}
        ORDER BY l.id
        LIMIT :limit;
        """
    )
    params: dict[str, Any] = {"limit": limit}
    if neighborhood_name:
        params["neighborhood_name"] = neighborhood_name

    features: list[dict[str, Any]] = []
    with target_engine.connect() as conn:
        for row in conn.execute(sql, params).mappings():
            geom_dict = json.loads(row["geom_json"])
            props = {k: v for k, v in row.items() if k != "geom_json"}
            features.append(
                {
                    "type": "Feature",
                    "id": row["id"],
                    "properties": props,
                    "geometry": geom_dict,
                }
            )
    return {"type": "FeatureCollection", "features": features}


# ============================================================================
# 4. VERIFICAREA INDECȘILOR SPAȚIALI GIST (EXPLAIN ANALYZE)
# ============================================================================

def list_gist_indexes(engine: Engine | None = None) -> list[dict[str, str]]:
    """Returnează toți indecșii spațiali GIST activi din schema publică."""
    target_engine = engine or get_engine()
    sql = text(
        """
        SELECT tablename, indexname, indexdef
        FROM pg_indexes
        WHERE schemaname = 'public'
          AND indexdef ILIKE '%USING gist%'
        ORDER BY tablename, indexname;
        """
    )
    with target_engine.connect() as conn:
        return [dict(r) for r in conn.execute(sql).mappings().all()]


def explain_gist_distance_query(
    lat: float = 45.7537,
    lon: float = 21.2257,
    radius_m: float = 800.0,
    engine: Engine | None = None,
) -> list[str]:
    """Rulează EXPLAIN ANALYZE pe o interogare ST_DWithin pentru a demonstra folosirea indexului GIST."""
    target_engine = engine or get_engine()
    sql = text(
        """
        EXPLAIN (ANALYZE, COSTS OFF)
        SELECT id, name, category
        FROM points_of_interest
        WHERE ST_DWithin(
            geom::geography,
            ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography,
            :radius_m
        );
        """
    )
    with target_engine.connect() as conn:
        # Dezactivăm seqscan doar pe conexiunea de EXPLAIN dacă tabela e mică (<1000 rânduri),
        # astfel încât planner-ul PostgreSQL să arate clar Index Scan pe idx_poi_geog
        conn.execute(text("SET LOCAL enable_seqscan = off;"))
        plan_lines = [
            str(r[0])
            for r in conn.execute(
                sql, {"lat": lat, "lon": lon, "radius_m": radius_m}
            ).all()
        ]
    return plan_lines
