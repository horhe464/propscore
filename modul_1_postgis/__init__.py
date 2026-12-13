"""Pachetul modul_1_postgis: ETL offline, schemă PostGIS cu indecși GIST și interogări spațiale."""

from modul_1_postgis.spatial_queries import (
    analyze_location,
    analyze_property_buffer,
    assign_listings_to_neighborhoods,
    explain_gist_distance_query,
    find_listings_by_spatial_distance_join,
    get_admin_and_neighborhood_at_point,
    get_listings_geojson,
    get_ml_training_features,
    get_nearest_pois,
    get_neighborhood_choropleth_geojson,
    list_gist_indexes,
)

__all__ = [
    "analyze_location",
    "analyze_property_buffer",
    "assign_listings_to_neighborhoods",
    "explain_gist_distance_query",
    "find_listings_by_spatial_distance_join",
    "get_admin_and_neighborhood_at_point",
    "get_listings_geojson",
    "get_ml_training_features",
    "get_nearest_pois",
    "get_neighborhood_choropleth_geojson",
    "list_gist_indexes",
]
