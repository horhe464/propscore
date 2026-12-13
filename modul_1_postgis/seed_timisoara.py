"""Script ETL de inițializare și populare PostGIS pentru Timișoara (100% offline, doar date reale)."""

from __future__ import annotations

import json
import logging
import math
from pathlib import Path
from typing import Any, Iterable

import geopandas as gpd
from shapely.geometry import Point
from sqlalchemy import Engine, text

from core.config import (
    COUNTIES_GPKG_PATH,
    MAX_VALID_PRICE_PER_SQM,
    MIN_VALID_PRICE_PER_SQM,
    RAW_LISTINGS_FILES,
    ROMANIA_PBF_PATH,
    WGS84_SRID,
)
from core.db import check_postgis, execute_sql_file, get_engine
from modul_1_postgis.pbf_extractor import extract_timisoara_from_local_files

logger = logging.getLogger(__name__)
SCHEMA_SQL_PATH = Path(__file__).resolve().parent / "schema.sql"


def _to_optional_int(val: Any) -> int | None:
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return None
    try:
        return int(round(float(val)))
    except (TypeError, ValueError):
        return None


def load_real_listings_from_json(
    json_paths: Iterable[Path] = RAW_LISTINGS_FILES,
    city_mpoly_wgs84: Any | None = None,
    min_price_per_sqm: float = MIN_VALID_PRICE_PER_SQM,
    max_price_per_sqm: float = MAX_VALID_PRICE_PER_SQM,
) -> gpd.GeoDataFrame:
    """Încarcă, deduplică și filtrează ofertele imobiliare reale din raw_data/*.json.

    Reguli de curățare:
    1. Deduplicare după `external_id` și după amprenta `(lat, lon, preț, suprafață)` pt. anunțuri republicate;
    2. Filtrare outlieri de preț pe m² în intervalul `[min_price_per_sqm, max_price_per_sqm]`;
    3. Filtrare spațială strict în interiorul poligonului UAT Municipiul Timișoara (`city_mpoly_wgs84`).
    """
    existing_paths = [p for p in json_paths if p.exists()]
    if not existing_paths:
        expected = ", ".join(str(p) for p in json_paths)
        raise FileNotFoundError(
            f"Nu s-au găsit fișierele JSON cu oferte reale în raw_data/ ({expected})."
        )

    raw_items: list[dict[str, Any]] = []
    for p in existing_paths:
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, list):
            raw_items.extend(data)

    seen_ids: set[int] = set()
    seen_signatures: set[tuple[float, float, int, float]] = set()
    dropped_duplicates = 0
    dropped_outliers = 0
    dropped_outside_uat = 0

    records: list[dict[str, Any]] = []
    for item in raw_items:
        ext_id = _to_optional_int(item.get("id"))
        if ext_id is not None and ext_id in seen_ids:
            dropped_duplicates += 1
            continue

        lat = item.get("latitude")
        lon = item.get("longitude")
        price = item.get("price")
        area = item.get("usable_surface_m2") or item.get("surface_m2")
        rooms = _to_optional_int(item.get("rooms")) or 1

        if lat is None or lon is None or price is None or area is None:
            continue

        lat_f = float(lat)
        lon_f = float(lon)
        price_f = float(price)
        area_f = round(float(area), 2)
        if price_f <= 0 or area_f <= 0:
            continue

        # 1. Filtrare outlieri de preț / m²
        price_per_sqm = price_f / area_f
        if not (min_price_per_sqm <= price_per_sqm <= max_price_per_sqm):
            dropped_outliers += 1
            continue

        # 2. Filtrare spațială pe conturul UAT Municipiul Timișoara
        pt = Point(lon_f, lat_f)
        if city_mpoly_wgs84 is not None and not city_mpoly_wgs84.contains(pt):
            dropped_outside_uat += 1
            continue

        # 3. Deduplicare anunțuri identice republicate cu ID diferit
        signature = (round(lat_f, 5), round(lon_f, 5), int(round(price_f)), round(area_f, 1))
        if signature in seen_signatures:
            dropped_duplicates += 1
            continue

        if ext_id is not None:
            seen_ids.add(ext_id)
        seen_signatures.add(signature)

        title = (item.get("title") or item.get("name") or "Ofertă imobiliară Timișoara").strip()
        prop_type = (item.get("property_type") or "apartment").strip().lower()
        subcat = (item.get("subcategory") or "").strip() or None
        floor_val = _to_optional_int(item.get("floor"))
        year_val = _to_optional_int(item.get("year_built"))
        source_area = (item.get("area") or "").strip() or None
        url = (item.get("url") or "").strip() or None

        records.append(
            {
                "external_id": ext_id,
                "title": title[:300],
                "property_type": prop_type,
                "subcategory": subcat,
                "price_eur": price_f,
                "area_sqm": area_f,
                "rooms": max(1, rooms),
                "floor": floor_val,
                "year_built": year_val,
                "source_area": source_area,
                "url": url,
                "geom": pt,
            }
        )

    if not records:
        raise ValueError("Nicio ofertă imobiliară validă nu a rămas după filtrare.")

    logger.info(
        "Oferte reale curățate: %d păstrate (eliminate: %d duplicate, %d outlieri preț/mp, %d în afara UAT Timișoara).",
        len(records),
        dropped_duplicates,
        dropped_outliers,
        dropped_outside_uat,
    )
    return gpd.GeoDataFrame(records, geometry="geom", crs=f"EPSG:{WGS84_SRID}")


def _insert_gdf_wkt(
    conn: Any,
    table_name: str,
    gdf: gpd.GeoDataFrame,
    columns: list[str],
) -> int:
    """Inserează eficient un GeoDataFrame în PostGIS folosind ST_GeomFromText(..., 4326)."""
    if gdf.empty:
        return 0

    col_list = ", ".join(columns + ["geom"])
    val_placeholders = ", ".join([f":{c}" for c in columns] + ["ST_GeomFromText(:wkt, 4326)"])
    stmt = text(f"INSERT INTO {table_name} ({col_list}) VALUES ({val_placeholders})")

    payload: list[dict[str, Any]] = []
    for _, row in gdf.iterrows():
        item = {
            c: (None if (row[c] is None or (isinstance(row[c], float) and math.isnan(row[c]))) else row[c])
            for c in columns
        }
        item["wkt"] = row["geom"].wkt
        payload.append(item)

    conn.execute(stmt, payload)
    return len(payload)


def seed_database(
    engine: Engine | None = None,
    romania_pbf_path: Path = ROMANIA_PBF_PATH,
    counties_gpkg_path: Path = COUNTIES_GPKG_PATH,
    listings_json_paths: Iterable[Path] = RAW_LISTINGS_FILES,
) -> dict[str, int]:
    """Inițializează schema PostGIS, indecșii GIST și populează toate tabelele pentru Timișoara."""
    target_engine = engine or get_engine()
    versions = check_postgis(target_engine)
    logger.info("Conectat la PostGIS: %s", versions["postgis_version"])

    execute_sql_file(SCHEMA_SQL_PATH, target_engine)
    logger.info("Schema SQL și indecșii spațiali GIST au fost aplicați.")

    layers = extract_timisoara_from_local_files(
        romania_pbf_path=romania_pbf_path,
        counties_gpkg_path=counties_gpkg_path,
    )
    admin_gdf = layers["admin_boundaries"]
    neighborhoods_gdf = layers["neighborhoods"]
    pois_gdf = layers["points_of_interest"]

    city_geom = admin_gdf.loc[admin_gdf["admin_type"] == "municipality", "geom"].iloc[0]
    listings_gdf = load_real_listings_from_json(
        json_paths=listings_json_paths,
        city_mpoly_wgs84=city_geom,
    )
    listing_cols = [
        "external_id",
        "title",
        "property_type",
        "subcategory",
        "price_eur",
        "area_sqm",
        "rooms",
        "floor",
        "year_built",
        "source_area",
        "url",
    ]

    with target_engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS real_estate_listings CASCADE;"))
        conn.exec_driver_sql(SCHEMA_SQL_PATH.read_text(encoding="utf-8"))
        conn.execute(
            text(
                "TRUNCATE TABLE real_estate_listings, points_of_interest, "
                "neighborhoods, admin_boundaries RESTART IDENTITY CASCADE;"
            )
        )

        n_admin = _insert_gdf_wkt(
            conn,
            "admin_boundaries",
            admin_gdf,
            ["name", "admin_type", "mnemonic", "region", "area_sqkm"],
        )
        n_neigh = _insert_gdf_wkt(
            conn,
            "neighborhoods",
            neighborhoods_gdf,
            ["name", "source_type", "center_lat", "center_lon", "area_sqkm"],
        )
        n_pois = _insert_gdf_wkt(
            conn,
            "points_of_interest",
            pois_gdf,
            ["osm_id", "osm_type", "name", "category", "subcategory", "area_sqm"],
        )
        n_props = _insert_gdf_wkt(
            conn,
            "real_estate_listings",
            listings_gdf,
            listing_cols,
        )

        # Intersecție spațială PostGIS pentru asignarea cartierului fiecărei oferte imobiliare
        conn.execute(
            text(
                """
                UPDATE real_estate_listings AS l
                SET neighborhood_id = n.id
                FROM neighborhoods AS n
                WHERE ST_Intersects(n.geom, l.geom);
                """
            )
        )
        conn.execute(text("ANALYZE admin_boundaries, neighborhoods, points_of_interest, real_estate_listings;"))

    summary = {
        "admin_boundaries": n_admin,
        "neighborhoods": n_neigh,
        "points_of_interest": n_pois,
        "real_estate_listings": n_props,
    }
    logger.info("Populare PostGIS completă: %s", summary)
    return summary


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    stats = seed_database()
    print("\n=== Baza de date PostGIS populată cu succes (Timișoara) ===")
    for table, count in stats.items():
        print(f"  • {table}: {count} înregistrări")
