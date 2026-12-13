"""Teste automate de integrare pentru Modulul 1 (PostGIS — Timișoara)."""

from __future__ import annotations

from core.config import (
    MAX_VALID_PRICE_PER_SQM,
    MIN_VALID_PRICE_PER_SQM,
    TIMISOARA_CENTER,
    TIMISOARA_CLIP_PBF_PATH,
)
from core.db import check_postgis
from modul_1_postgis.spatial_queries import (
    analyze_location,
    analyze_property_buffer,
    explain_gist_distance_query,
    find_listings_by_spatial_distance_join,
    get_admin_and_neighborhood_at_point,
    get_listings_geojson,
    get_ml_training_features,
    get_nearest_pois,
    get_neighborhood_choropleth_geojson,
    list_gist_indexes,
)


def test_postgis_extension_active() -> None:
    versions = check_postgis()
    assert "PostgreSQL" in versions["postgres_version"]
    assert "POSTGIS=" in versions["postgis_version"]


def test_clipped_pbf_exists_for_module_2_reuse() -> None:
    assert TIMISOARA_CLIP_PBF_PATH.exists()
    assert TIMISOARA_CLIP_PBF_PATH.stat().st_size > 500_000


def test_gist_spatial_indexes_created() -> None:
    indexes = list_gist_indexes()
    index_names = {idx["indexname"] for idx in indexes}
    expected = {
        "idx_admin_boundaries_geom",
        "idx_neighborhoods_geom",
        "idx_poi_geom",
        "idx_poi_geog",
        "idx_listings_geom",
        "idx_listings_geog",
    }
    assert expected.issubset(index_names)


def test_spatial_intersection_piata_victoriei() -> None:
    lat, lon = TIMISOARA_CENTER
    info = get_admin_and_neighborhood_at_point(lat=lat, lon=lon)
    assert info["county_name"] is not None
    assert "Timi" in info["county_name"]
    assert info["municipality_name"] == "Timișoara"
    assert info["neighborhood_name"] is not None


def test_choropleth_neighborhood_aggregation() -> None:
    fc = get_neighborhood_choropleth_geojson()
    assert fc["type"] == "FeatureCollection"
    assert len(fc["features"]) >= 10
    total_listings = sum(f["properties"]["listing_count"] for f in fc["features"])
    total_pois = sum(f["properties"]["total_pois"] for f in fc["features"])
    assert total_listings >= 250
    assert total_pois >= 100


def test_buffer_and_nearest_distance_join() -> None:
    lat, lon = TIMISOARA_CENTER
    buf = analyze_property_buffer(lat=lat, lon=lon, radius_m=800.0)
    assert buf["buffer_geojson"]["geometry"]["type"] in ("Polygon", "MultiPolygon")
    assert buf["counts"]["park"] >= 1
    assert buf["counts"]["school"] >= 1
    assert buf["counts"]["transit"] >= 1

    nearest = get_nearest_pois(lat=lat, lon=lon)
    assert set(nearest.keys()) == {"school", "park", "transit"}
    for poi in nearest.values():
        assert 0.0 <= poi.distance_m <= 1500.0


def test_analyze_location_contract_for_pyqt() -> None:
    lat, lon = TIMISOARA_CENTER
    metrics = analyze_location(lat=lat, lon=lon, buffer_radius_m=800.0)
    assert metrics.municipality_name == "Timișoara"
    assert metrics.neighborhood_name is not None
    assert metrics.dist_nearest_park_m is not None and metrics.dist_nearest_park_m < 1000.0
    assert len(metrics.nearby_pois_geojson["features"]) >= 3


def test_spatial_distance_join_filter_and_ml_dataset() -> None:
    filtered = find_listings_by_spatial_distance_join(
        max_park_dist_m=800.0,
        max_school_dist_m=800.0,
        max_transit_dist_m=600.0,
    )
    assert not filtered.empty
    assert "price_per_sqm" in filtered.columns

    ml_df = get_ml_training_features()
    assert len(ml_df) >= 250
    required_cols = {
        "listing_id",
        "lat",
        "lon",
        "area_sqm",
        "rooms",
        "year_built",
        "dist_center_m",
        "dist_school_m",
        "dist_park_m",
        "dist_transit_m",
        "schools_in_buffer",
        "parks_in_buffer",
        "transit_in_buffer",
        "price_per_sqm",
    }
    assert required_cols.issubset(set(ml_df.columns))
    assert ml_df["dist_park_m"].notna().all()
    assert ml_df["dist_center_m"].notna().all()
    assert (ml_df["price_per_sqm"] >= MIN_VALID_PRICE_PER_SQM).all()
    assert (ml_df["price_per_sqm"] <= MAX_VALID_PRICE_PER_SQM).all()

    listings_fc = get_listings_geojson(limit=25)
    assert len(listings_fc["features"]) == 25


def test_explain_plan_uses_gist_index() -> None:
    plan_lines = explain_gist_distance_query()
    joined = "\n".join(plan_lines)
    assert "idx_poi_geog" in joined
