"""Script demonstrativ CLI pentru Modulul 1 (PostGIS — Timișoara)."""

from __future__ import annotations

from core.config import TIMISOARA_CENTER
from modul_1_postgis.spatial_queries import (
    analyze_location,
    explain_gist_distance_query,
    find_listings_by_spatial_distance_join,
    get_ml_training_features,
    get_neighborhood_choropleth_geojson,
    list_gist_indexes,
)


def run_demo() -> None:
    print("=" * 76)
    print(" PropScore GIS — Demonstrație Modul 1 (PostGIS: Timișoara)")
    print("=" * 76)

    # 1. Verificare indecși GIST
    gist_indexes = list_gist_indexes()
    print(f"\n[1] Indecși Spațiali GIST activi în PostGIS ({len(gist_indexes)} găsiți):")
    for idx in gist_indexes:
        print(f"    • {idx['tablename']} -> {idx['indexname']}")

    # 2. Statistici Choropleth pe cartiere (Intersecție ST_Intersects)
    choropleth = get_neighborhood_choropleth_geojson()
    features = choropleth["features"]
    print(f"\n[2] Cartiere încărcate pentru harta Choropleth: {len(features)}")
    top_nb = sorted(
        features,
        key=lambda f: f["properties"]["avg_price_per_sqm"],
        reverse=True,
    )[:5]
    print("    Top 5 cartiere după prețul mediu / mp:")
    for f in top_nb:
        p = f["properties"]
        print(
            f"    • {p['name']:<24} | {p['avg_price_per_sqm']:>7.1f} EUR/mp | "
            f"Oferte: {p['listing_count']:>2} | POI-uri: {p['total_pois']:>3} "
            f"(Școli: {p['schools_count']}, Parcuri: {p['parks_count']}, Transport: {p['transit_count']})"
        )

    # 3. Analiză Buffer + Distance Join + Intersecție pe Piața Victoriei
    lat, lon = TIMISOARA_CENTER
    metrics = analyze_location(lat=lat, lon=lon, buffer_radius_m=800.0)
    print(f"\n[3] Analiză locație centrală ({lat}, {lon}):")
    print(
        f"    • Localizare (ST_Contains): Județul {metrics.county_name}, "
        f"UAT {metrics.municipality_name}, Cartier '{metrics.neighborhood_name}'"
    )
    print(f"    • Cele mai apropiate facilități (GIST KNN <->):")
    for cat, poi in metrics.nearest_pois.items():
        print(f"      - {cat:<8}: {poi.name or '(fără nume)'} la {poi.distance_m:.1f} m")
    print(
        f"    • Facilități în buffer de {int(metrics.buffer_radius_m)} m (ST_Buffer / ST_DWithin): "
        f"{metrics.count_schools_buffer} școli, "
        f"{metrics.count_parks_buffer} parcuri, "
        f"{metrics.count_transit_buffer} stații transport"
    )

    # 4. Filtru multi-criterial Distance Join pe oferte
    filtered = find_listings_by_spatial_distance_join(
        max_park_dist_m=350.0,
        max_school_dist_m=500.0,
        max_transit_dist_m=250.0,
    )
    print(
        f"\n[4] Oferte găsite prin Spatial Distance Join "
        f"(parc <= 350m, școală <= 500m, stație <= 250m): {len(filtered)} proprietăți"
    )

    # 5. Export tabel features pentru Modulul 3 (ML Regresie)
    ml_df = get_ml_training_features()
    print(
        f"\n[5] Dataset pregătit pentru Modulul 3 (Random Forest / Linear Regression): "
        f"{ml_df.shape[0]} rânduri x {ml_df.shape[1]} coloane"
    )

    # 6. Plan de execuție EXPLAIN ANALYZE pe indexul GIST
    print("\n[6] Plan EXPLAIN ANALYZE pe interogarea ST_DWithin (dovadă Index GIST):")
    for line in explain_gist_distance_query(lat=lat, lon=lon, radius_m=800.0):
        print(f"    {line}")


if __name__ == "__main__":
    run_demo()
