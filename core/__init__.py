"""Pachetul core: configurări, conexiune DB PostGIS și contracte de date."""

from core.config import (
    COUNTIES_GPKG_PATH,
    DATABASE_URL,
    DEFAULT_BUFFER_RADIUS_M,
    MAX_VALID_PRICE_PER_SQM,
    MIN_VALID_PRICE_PER_SQM,
    PROJECT_ROOT,
    ROMANIA_PBF_PATH,
    STEREO70_SRID,
    TARGET_CITY_NAME,
    TARGET_COUNTY_MNEMONIC,
    TIMISOARA_BBOX,
    TIMISOARA_CENTER,
    TIMISOARA_CLIP_PBF_PATH,
    WGS84_SRID,
)
from core.schemas import (
    EnvironmentAndPriceResult,
    IsochroneResult,
    NearestPOI,
    SpatialMetrics,
    UrbanQualityWeights,
)

__all__ = [
    "COUNTIES_GPKG_PATH",
    "DATABASE_URL",
    "DEFAULT_BUFFER_RADIUS_M",
    "DEFAULT_SRID",
    "EnvironmentAndPriceResult",
    "IsochroneResult",
    "MAX_VALID_PRICE_PER_SQM",
    "MIN_VALID_PRICE_PER_SQM",
    "NearestPOI",
    "PROJECT_ROOT",
    "ROMANIA_PBF_PATH",
    "STEREO70_SRID",
    "SpatialMetrics",
    "TARGET_CITY_NAME",
    "TARGET_COUNTY_MNEMONIC",
    "TIMISOARA_BBOX",
    "TIMISOARA_CENTER",
    "TIMISOARA_CLIP_PBF_PATH",
    "UrbanQualityWeights",
    "WGS84_SRID",
]

DEFAULT_SRID = WGS84_SRID
