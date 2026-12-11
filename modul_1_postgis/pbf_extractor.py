"""Extractor offline din counties.gpkg (EPSG:3844) și romania.osm.pbf (EPSG:4326) pentru Timișoara."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import geopandas as gpd
import osmium
import pandas as pd
from shapely import voronoi_polygons
from shapely.geometry import (
    GeometryCollection,
    LineString,
    MultiPolygon,
    Point,
    Polygon,
)
from shapely.ops import linemerge, polygonize, unary_union

from core.config import (
    COUNTIES_GPKG_LAYER,
    COUNTIES_GPKG_PATH,
    ROMANIA_PBF_PATH,
    STEREO70_SRID,
    TARGET_CITY_NAME,
    TARGET_COUNTY_MNEMONIC,
    TIMISOARA_BBOX,
    TIMISOARA_CLIP_PBF_PATH,
    WGS84_SRID,
)

logger = logging.getLogger(__name__)

SCHOOL_AMENITIES = {"school", "kindergarten", "college", "university"}
PARK_LEISURE = {"park", "garden", "nature_reserve"}
PLACE_NEIGHBORHOODS = {"suburb", "quarter", "neighbourhood"}


def ensure_multipolygon(geom: Polygon | MultiPolygon | GeometryCollection) -> MultiPolygon:
    """Convertește orice Polygon / GeometryCollection valid într-un MultiPolygon."""
    if isinstance(geom, MultiPolygon):
        return geom
    if isinstance(geom, Polygon):
        return MultiPolygon([geom])
    polys = [
        g for g in getattr(geom, "geoms", [])
        if isinstance(g, (Polygon, MultiPolygon)) and not g.is_empty
    ]
    flat: list[Polygon] = []
    for p in polys:
        if isinstance(p, Polygon):
            flat.append(p)
        else:
            flat.extend(list(p.geoms))
    if not flat:
        raise ValueError("Geometria nu conține niciun poligon valid.")
    return MultiPolygon(flat)


def extract_timis_county(gpkg_path: Path = COUNTIES_GPKG_PATH) -> gpd.GeoDataFrame:
    """Citește Județul Timiș din counties.gpkg (EPSG:3844 Stereo70) și reproiectează în EPSG:4326."""
    if not gpkg_path.exists():
        raise FileNotFoundError(f"Fișierul GeoPackage lipsește: {gpkg_path}")

    gdf = gpd.read_file(gpkg_path, layer=COUNTIES_GPKG_LAYER)
    timis = gdf[gdf["mnemonic"] == TARGET_COUNTY_MNEMONIC].copy()
    if timis.empty:
        timis = gdf[gdf["name"].str.contains("Timi", case=False, na=False)].copy()
    if timis.empty:
        raise ValueError("Județul Timiș nu a fost găsit în counties.gpkg.")

    # Calculăm aria exactă în km² în proiecția oficială Stereo70 (metri)
    timis_metric = timis.to_crs(epsg=STEREO70_SRID)
    timis["area_sqkm"] = (timis_metric.geometry.area / 1_000_000.0).round(3)
    timis["admin_type"] = "county"

    timis_wgs84 = timis.to_crs(epsg=WGS84_SRID)
    timis_wgs84["geom"] = timis_wgs84.geometry.apply(ensure_multipolygon)
    result = gpd.GeoDataFrame(
        timis_wgs84[["name", "admin_type", "mnemonic", "region", "area_sqkm", "geom"]],
        geometry="geom",
        crs=f"EPSG:{WGS84_SRID}",
    )
    return result


def ensure_timisoara_clip_pbf(
    romania_pbf_path: Path = ROMANIA_PBF_PATH,
    clip_pbf_path: Path = TIMISOARA_CLIP_PBF_PATH,
    bbox: tuple[float, float, float, float] = TIMISOARA_BBOX,
    force_rebuild: bool = False,
) -> Path:
    """Creează (dacă nu există deja) data/timisoara.osm.pbf decupat rapid în C++ din romania.osm.pbf.

    Folosește osmium.FileProcessor + KeyFilter + BackReferenceWriter astfel încât
    filtrarea fișierului de ~314 MB durează ~15-25 secunde și păstrează integritatea
    tuturor nodurilor pentru străzi (Modulul 2 NetworkX), limite și POI-uri (Modulul 1).
    """
    if clip_pbf_path.exists() and clip_pbf_path.stat().st_size > 100_000 and not force_rebuild:
        logger.info("Folosim PBF-ul local deja decupat: %s", clip_pbf_path)
        return clip_pbf_path

    if not romania_pbf_path.exists():
        raise FileNotFoundError(f"Fișierul OSM PBF lipsește: {romania_pbf_path}")

    clip_pbf_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = clip_pbf_path.with_suffix(".tmp.pbf")
    if tmp_path.exists():
        tmp_path.unlink()

    margin_deg = 0.03
    min_lon = bbox[0] - margin_deg
    min_lat = bbox[1] - margin_deg
    max_lon = bbox[2] + margin_deg
    max_lat = bbox[3] + margin_deg

    logger.info("Decupăm rapid în C++ zona Timișoara din %s -> %s ...", romania_pbf_path.name, clip_pbf_path)
    fp = (
        osmium.FileProcessor(str(romania_pbf_path))
        .with_locations()
        .with_filter(
            osmium.filter.KeyFilter(
                "place",
                "amenity",
                "leisure",
                "highway",
                "railway",
                "public_transport",
                "boundary",
                "footway",
            )
        )
    )

    kept_node_ids: set[int] = set()
    kept_way_ids: set[int] = set()

    with osmium.BackReferenceWriter(
        str(tmp_path),
        ref_src=str(romania_pbf_path),
        overwrite=True,
        remove_tags=False,
        relation_depth=1,
    ) as writer:
        for obj in fp:
            if obj.is_node():
                if obj.location.valid():
                    lon, lat = obj.location.lon, obj.location.lat
                    if min_lon <= lon <= max_lon and min_lat <= lat <= max_lat:
                        kept_node_ids.add(obj.id)
                        writer.add(obj)
            elif obj.is_way():
                for nd in obj.nodes:
                    if nd.location.valid():
                        lon, lat = nd.location.lon, nd.location.lat
                        if min_lon <= lon <= max_lon and min_lat <= lat <= max_lat:
                            kept_way_ids.add(obj.id)
                            writer.add(obj)
                        break
            elif obj.is_relation():
                name = (obj.tags.get("name") or "").strip()
                is_tm_boundary = (
                    obj.tags.get("boundary") == "administrative"
                    and obj.tags.get("admin_level") == "8"
                    and name in {"Timișoara", "Municipiul Timișoara", "Timisoara"}
                )
                is_park_or_school_rel = (
                    obj.tags.get("leisure") in PARK_LEISURE
                    or obj.tags.get("amenity") in SCHOOL_AMENITIES
                )
                has_local_member = any(
                    (m.type == "w" and m.ref in kept_way_ids)
                    or (m.type == "n" and m.ref in kept_node_ids)
                    for m in obj.members
                )
                if is_tm_boundary or has_local_member or is_park_or_school_rel:
                    writer.add(obj)

    if clip_pbf_path.exists():
        clip_pbf_path.unlink()
    tmp_path.rename(clip_pbf_path)
    logger.info(
        "Decupare finalizată: %s (%.2f MB)",
        clip_pbf_path,
        clip_pbf_path.stat().st_size / (1024 * 1024),
    )
    return clip_pbf_path


def _classify_poi_tags(tags: Any) -> tuple[str, str] | None:
    """Clasifică tag-urile OSM în ('school' | 'park' | 'transit', subcategorie)."""
    amenity = tags.get("amenity")
    if amenity in SCHOOL_AMENITIES:
        return ("school", amenity)

    leisure = tags.get("leisure")
    if leisure in PARK_LEISURE:
        return ("park", leisure)

    highway = tags.get("highway")
    railway = tags.get("railway")
    public_transport = tags.get("public_transport")

    if railway == "tram_stop" or tags.get("tram") == "yes":
        return ("transit", "tram_stop")
    if highway == "bus_stop" or tags.get("bus") == "yes" or tags.get("trolleybus") == "yes":
        return ("transit", "bus_stop")
    if public_transport in {"platform", "stop_position"}:
        return ("transit", public_transport)

    return None


class _TimisoaraSpatialExtractor(osmium.SimpleHandler):
    """Extrage limita UAT Timișoara, cartierele și POI-urile dintr-un fișier OSM PBF."""

    def __init__(self) -> None:
        super().__init__()
        self.node_coords: dict[int, tuple[float, float]] = {}
        self.way_coords: dict[int, list[tuple[float, float]]] = {}
        self.city_polygons: list[Polygon | MultiPolygon] = []
        self.neighborhood_seeds: list[dict[str, Any]] = []
        self.raw_pois: list[dict[str, Any]] = []

    def node(self, n: Any) -> None:
        if not n.location.valid():
            return
        lon, lat = n.location.lon, n.location.lat
        self.node_coords[n.id] = (lon, lat)

        if not n.tags:
            return

        place = n.tags.get("place")
        name = n.tags.get("name")
        if place in PLACE_NEIGHBORHOODS and name:
            self.neighborhood_seeds.append(
                {"name": name.strip(), "place": place, "lon": lon, "lat": lat}
            )

        poi_cls = _classify_poi_tags(n.tags)
        if poi_cls is not None:
            category, subcat = poi_cls
            self.raw_pois.append(
                {
                    "osm_id": int(n.id),
                    "osm_type": "node",
                    "name": name.strip() if name else None,
                    "category": category,
                    "subcategory": subcat,
                    "poly_geom": None,
                    "point_geom": Point(lon, lat),
                }
            )

    def way(self, w: Any) -> None:
        coords = [
            self.node_coords[nd.ref]
            for nd in w.nodes
            if nd.ref in self.node_coords
        ]
        if len(coords) < 2:
            return
        self.way_coords[w.id] = coords

        if not w.tags:
            return

        is_closed = len(coords) >= 4 and coords[0] == coords[-1]
        if not is_closed:
            return

        poly = Polygon(coords)
        if not poly.is_valid:
            poly = poly.buffer(0)
        if poly.is_empty:
            return

        rep_pt = poly.representative_point()
        name = w.tags.get("name")
        place = w.tags.get("place")
        if place in PLACE_NEIGHBORHOODS and name:
            self.neighborhood_seeds.append(
                {
                    "name": name.strip(),
                    "place": place,
                    "lon": rep_pt.x,
                    "lat": rep_pt.y,
                }
            )

        poi_cls = _classify_poi_tags(w.tags)
        if poi_cls is not None:
            category, subcat = poi_cls
            self.raw_pois.append(
                {
                    "osm_id": int(w.id),
                    "osm_type": "way",
                    "name": name.strip() if name else None,
                    "category": category,
                    "subcategory": subcat,
                    "poly_geom": poly,
                    "point_geom": rep_pt,
                }
            )

    def relation(self, r: Any) -> None:
        if not r.tags:
            return

        name = (r.tags.get("name") or "").strip()
        boundary = r.tags.get("boundary")
        admin_level = r.tags.get("admin_level")

        # Limita administrativă UAT Municipiul Timișoara (admin_level=8)
        if (
            boundary == "administrative"
            and admin_level == "8"
            and name in {"Timișoara", "Municipiul Timișoara", "Timisoara"}
        ):
            poly = self._assemble_relation_polygon(r)
            if poly is not None and not poly.is_empty:
                self.city_polygons.append(poly)
            return

        # Parcuri sau campusuri mari definite ca relații multipolygon
        poi_cls = _classify_poi_tags(r.tags)
        if poi_cls is not None:
            poly = self._assemble_relation_polygon(r)
            if poly is not None and not poly.is_empty:
                category, subcat = poi_cls
                self.raw_pois.append(
                    {
                        "osm_id": int(r.id),
                        "osm_type": "relation",
                        "name": name if name else None,
                        "category": category,
                        "subcategory": subcat,
                        "poly_geom": poly,
                        "point_geom": poly.representative_point(),
                    }
                )

    def _assemble_relation_polygon(self, r: Any) -> Polygon | MultiPolygon | None:
        outer_lines = []
        for m in r.members:
            if m.type == "w" and m.role in ("outer", "") and m.ref in self.way_coords:
                coords = self.way_coords[m.ref]
                if len(coords) >= 2:
                    outer_lines.append(LineString(coords))
        if not outer_lines:
            return None
        merged = linemerge(outer_lines)
        polys = list(polygonize(merged))
        if not polys:
            return None
        unioned = unary_union(polys)
        if not unioned.is_valid:
            unioned = unioned.buffer(0)
        return unioned if isinstance(unioned, (Polygon, MultiPolygon)) else None


def _build_voronoi_neighborhoods(
    seeds: list[dict[str, Any]],
    city_mpoly: MultiPolygon,
) -> gpd.GeoDataFrame:
    """Construiește poligoanele cartierelor Timișoarei decupate exact pe conturul UAT-ului."""
    # Filtrăm doar cartierele aflate în interiorul Municipiului Timișoara și deduplicăm după nume
    seen_names: set[str] = set()
    valid_seeds: list[dict[str, Any]] = []
    # Prioritizăm suburb > quarter > neighbourhood
    priority = {"suburb": 0, "quarter": 1, "neighbourhood": 2}
    sorted_seeds = sorted(seeds, key=lambda s: priority.get(s["place"], 3))

    for s in sorted_seeds:
        norm = s["name"].lower()
        if norm in seen_names or norm in {"timișoara", "timisoara"}:
            continue
        pt = Point(s["lon"], s["lat"])
        if city_mpoly.contains(pt):
            seen_names.add(norm)
            valid_seeds.append(s)

    seeds_gdf = gpd.GeoDataFrame(
        valid_seeds,
        geometry=[Point(s["lon"], s["lat"]) for s in valid_seeds],
        crs=f"EPSG:{WGS84_SRID}",
    )
    city_gdf = gpd.GeoDataFrame(
        [{"name": TARGET_CITY_NAME}],
        geometry=[city_mpoly],
        crs=f"EPSG:{WGS84_SRID}",
    )

    # Calculăm diagrama Voronoi în proiecția metrică Stereo70 (EPSG:3844)
    seeds_metric = seeds_gdf.to_crs(epsg=STEREO70_SRID)
    city_metric_poly = city_gdf.to_crs(epsg=STEREO70_SRID).geometry.iloc[0]

    multi_pts = unary_union(seeds_metric.geometry.tolist())
    vor_collection = voronoi_polygons(
        multi_pts,
        extend_to=city_metric_poly.envelope.buffer(5000.0),
    )

    records: list[dict[str, Any]] = []
    for cell in vor_collection.geoms:
        clipped = cell.intersection(city_metric_poly)
        if clipped.is_empty:
            continue
        # Identificăm seed-ul căruia îi aparține celula Voronoi
        matched_idx = None
        for idx, pt in enumerate(seeds_metric.geometry):
            if cell.contains(pt) or cell.touches(pt):
                matched_idx = idx
                break
        if matched_idx is None:
            continue

        seed_row = seeds_gdf.iloc[matched_idx]
        area_sqkm = round(clipped.area / 1_000_000.0, 3)
        records.append(
            {
                "name": seed_row["name"],
                "source_type": f"osm_{seed_row['place']}_voronoi",
                "center_lat": float(seed_row["lat"]),
                "center_lon": float(seed_row["lon"]),
                "area_sqkm": area_sqkm,
                "geom": clipped,
            }
        )

    nb_metric_gdf = gpd.GeoDataFrame(records, geometry="geom", crs=f"EPSG:{STEREO70_SRID}")
    # Dacă două celule ar fi primit același nume, le unim
    nb_metric_gdf = nb_metric_gdf.dissolve(
        by="name",
        as_index=False,
        aggfunc={
            "source_type": "first",
            "center_lat": "first",
            "center_lon": "first",
            "area_sqkm": "sum",
        },
    )
    nb_wgs84 = nb_metric_gdf.to_crs(epsg=WGS84_SRID)
    nb_wgs84["area_sqkm"] = nb_wgs84["area_sqkm"].round(3)
    nb_wgs84["geom"] = nb_wgs84.geometry.apply(ensure_multipolygon)
    return nb_wgs84


def _clean_and_clip_pois(
    raw_pois: list[dict[str, Any]],
    city_mpoly: MultiPolygon,
) -> gpd.GeoDataFrame:
    """Filtrează POI-urile în interiorul UAT Timișoara, calculează ariile parcurilor și elimină duplicatele."""
    inside = [p for p in raw_pois if city_mpoly.contains(p["point_geom"])]
    if not inside:
        raise ValueError("Nu s-au găsit POI-uri în interiorul limitei Municipiului Timișoara.")

    df = pd.DataFrame(inside)

    # Calculăm suprafața în m² în Stereo70 pentru poligoanele de parcuri
    poly_mask = df["poly_geom"].notna()
    df["area_sqm"] = None
    if poly_mask.any():
        poly_series = gpd.GeoSeries(
            df.loc[poly_mask, "poly_geom"].tolist(),
            index=df.index[poly_mask],
            crs=f"EPSG:{WGS84_SRID}",
        ).to_crs(epsg=STEREO70_SRID)
        df.loc[poly_mask, "area_sqm"] = poly_series.area.round(2)

    # Eliminăm micro-grădinile private fără nume (< 300 m²) ca să păstrăm parcurile urbane reale
    keep_park = ~(
        (df["category"] == "park")
        & df["name"].isna()
        & df["area_sqm"].notna()
        & (df["area_sqm"] < 300.0)
    )
    df = df[keep_park].copy()

    gdf = gpd.GeoDataFrame(df, geometry="point_geom", crs=f"EPSG:{WGS84_SRID}")
    gdf_metric = gdf.to_crs(epsg=STEREO70_SRID)

    # Deduplicăm stațiile de transport și școlile/parcurile mapate dublu (nod + poligon cu același nume < 35m)
    gdf["grid_x"] = (gdf_metric.geometry.x / 35.0).round().astype(int)
    gdf["grid_y"] = (gdf_metric.geometry.y / 35.0).round().astype(int)
    gdf["has_name"] = gdf["name"].notna().astype(int)
    gdf["is_poly"] = gdf["poly_geom"].notna().astype(int)

    gdf = gdf.sort_values(
        by=["has_name", "is_poly"], ascending=[False, False]
    ).drop_duplicates(subset=["category", "name", "grid_x", "grid_y"], keep="first")

    gdf = gdf.rename(columns={"point_geom": "geom"})
    return gpd.GeoDataFrame(
        gdf[["osm_id", "osm_type", "name", "category", "subcategory", "area_sqm", "geom"]],
        geometry="geom",
        crs=f"EPSG:{WGS84_SRID}",
    ).reset_index(drop=True)


def extract_timisoara_from_local_files(
    romania_pbf_path: Path = ROMANIA_PBF_PATH,
    counties_gpkg_path: Path = COUNTIES_GPKG_PATH,
) -> dict[str, gpd.GeoDataFrame]:
    """Pipeline complet offline: extrage județul Timiș, UAT Timișoara, cartierele și POI-urile."""
    county_gdf = extract_timis_county(counties_gpkg_path)
    clip_pbf = ensure_timisoara_clip_pbf(romania_pbf_path=romania_pbf_path)

    extractor = _TimisoaraSpatialExtractor()
    extractor.apply_file(str(clip_pbf), locations=False)

    if extractor.city_polygons:
        city_union = unary_union(extractor.city_polygons)
        city_mpoly = ensure_multipolygon(city_union)
    else:
        # Fallback sigur pe bounding box dacă relația admin_level=8 ar lipsi
        min_lon, min_lat, max_lon, max_lat = TIMISOARA_BBOX
        fallback_box = Polygon(
            [
                (min_lon, min_lat),
                (max_lon, min_lat),
                (max_lon, max_lat),
                (min_lon, max_lat),
            ]
        )
        city_mpoly = ensure_multipolygon(fallback_box)

    city_metric = (
        gpd.GeoSeries([city_mpoly], crs=f"EPSG:{WGS84_SRID}")
        .to_crs(epsg=STEREO70_SRID)
        .iloc[0]
    )
    city_gdf = gpd.GeoDataFrame(
        [
            {
                "name": TARGET_CITY_NAME,
                "admin_type": "municipality",
                "mnemonic": TARGET_COUNTY_MNEMONIC,
                "region": "Vest",
                "area_sqkm": round(city_metric.area / 1_000_000.0, 3),
                "geom": city_mpoly,
            }
        ],
        geometry="geom",
        crs=f"EPSG:{WGS84_SRID}",
    )

    admin_gdf = pd.concat([county_gdf, city_gdf], ignore_index=True)
    admin_gdf = gpd.GeoDataFrame(admin_gdf, geometry="geom", crs=f"EPSG:{WGS84_SRID}")

    neighborhoods_gdf = _build_voronoi_neighborhoods(
        seeds=extractor.neighborhood_seeds,
        city_mpoly=city_mpoly,
    )
    pois_gdf = _clean_and_clip_pois(
        raw_pois=extractor.raw_pois,
        city_mpoly=city_mpoly,
    )

    return {
        "admin_boundaries": admin_gdf,
        "neighborhoods": neighborhoods_gdf,
        "points_of_interest": pois_gdf,
    }
