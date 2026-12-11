"""Contracte de date (dataclasses) partajate între Modulele 1, 2, 3 și 4 (PyQt)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class NearestPOI:
    """Informații despre cel mai apropiat punct de interes dintr-o categorie."""

    category: str
    name: str | None
    subcategory: str | None
    distance_m: float
    lat: float
    lon: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SpatialMetrics:
    """Rezultatul analizei spațiale din Modulul 1 (PostGIS) pentru o locație (lat, lon)."""

    lat: float
    lon: float
    county_name: str | None
    municipality_name: str | None
    neighborhood_name: str | None
    dist_nearest_school_m: float | None
    dist_nearest_park_m: float | None
    dist_nearest_transit_m: float | None
    count_schools_buffer: int
    count_parks_buffer: int
    count_transit_buffer: int
    buffer_radius_m: float
    nearest_pois: dict[str, NearestPOI] = field(default_factory=dict)
    buffer_geojson: dict[str, Any] = field(default_factory=dict)
    nearby_pois_geojson: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class IsochroneResult:
    """Contract de output pentru Modulul 2 (NetworkX - Izocrone Pietonale)."""

    isochrones_geojson: dict[str, Any]
    area_5min_sqm: float
    area_10min_sqm: float
    area_15min_sqm: float
    accessibility_score: float


@dataclass
class EnvironmentAndPriceResult:
    """Contract de output pentru Modulul 3 (Rasterio NDVI + Regresie ML)."""

    ndvi_mean: float
    green_coverage_pct: float
    predicted_price_per_sqm: float


@dataclass
class UrbanQualityWeights:
    """Ponderile controlate din slider-ele interfeței PyQt (Modulul 4)."""

    education: float = 0.20
    green_space: float = 0.25
    transit: float = 0.20
    walkability: float = 0.20
    air_quality: float = 0.15
