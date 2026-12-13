"""Configurări centrale pentru proiectul PropScore GIS (Timișoara)."""

from __future__ import annotations

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if load_dotenv is not None:
    load_dotenv(PROJECT_ROOT / ".env")

# Directoare și fișiere GIS locale (offline)
DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = PROJECT_ROOT / "raw_data"


def _resolve_local_file(filename: str, env_var: str) -> Path:
    env_val = os.getenv(env_var)
    if env_val:
        return Path(env_val)
    raw_candidate = RAW_DATA_DIR / filename
    if raw_candidate.exists():
        return raw_candidate
    return PROJECT_ROOT / filename


ROMANIA_PBF_PATH = _resolve_local_file("romania.osm.pbf", "ROMANIA_PBF_PATH")
COUNTIES_GPKG_PATH = _resolve_local_file("counties.gpkg", "COUNTIES_GPKG_PATH")
COUNTIES_GPKG_LAYER = "ro_admin_county_polygon"
TIMISOARA_CLIP_PBF_PATH = DATA_DIR / "timisoara.osm.pbf"
RAW_LISTINGS_FILES = (
    RAW_DATA_DIR / "apartments.json",
    RAW_DATA_DIR / "garsoniera_timisoara.json",
    RAW_DATA_DIR / "houses_timisoara.json",
)

# Conexiune Docker PostgreSQL + PostGIS (valori implicite aliniate cu docker-compose.yml)
POSTGRES_USER = os.getenv("POSTGRES_USER", "propscore")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "propscore_pass")
POSTGRES_DB = os.getenv("POSTGRES_DB", "propscore_gis")
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_PORT = int(os.getenv("POSTGRES_PORT", "5432"))

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    (
        f"postgresql+psycopg2://{POSTGRES_USER}:{POSTGRES_PASSWORD}"
        f"@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}"
    ),
)

# Constante spațiale și CRS
WGS84_SRID = 4326       # Coordonate geografice (lat/lon) pt. stocare și GeoJSON/PyQt
STEREO70_SRID = 3844    # Sistemul oficial metric al României (folosit în counties.gpkg)

TARGET_COUNTY_MNEMONIC = "TM"
TARGET_CITY_NAME = "Timișoara"

# Piața Victoriei (Catedrala / Opera din Timișoara) -> (lat, lon)
TIMISOARA_CENTER: tuple[float, float] = (45.7537, 21.2257)

# Bounding Box extins pentru Municipiul Timișoara -> (min_lon, min_lat, max_lon, max_lat)
TIMISOARA_BBOX: tuple[float, float, float, float] = (21.08, 45.66, 21.38, 45.86)

DEFAULT_BUFFER_RADIUS_M = 800.0

# Praguri de curățare outlieri pentru ofertele imobiliare reale (EUR / m²)
MIN_VALID_PRICE_PER_SQM = 600.0
MAX_VALID_PRICE_PER_SQM = 5000.0
