# Arhitectura Proiectului PropScore GIS (Timișoara)

Acest document definește arhitectura comună și contractele Python dintre cele 4 module ale aplicației **PropScore GIS**, conform cerințelor tehnice din slide-uri.

## 1. Pornire Rapidă (Pentru Toată Echipa)

### Cerințe preliminare
- **Docker Desktop** pornit
- Fișierele locale brute plasate în folderul `raw_data/` (ignorat în Git prin `.gitignore`):
  - `raw_data/romania.osm.pbf` și `raw_data/counties.gpkg`
  - `raw_data/apartments.json`, `raw_data/garsoniera_timisoara.json`, `raw_data/houses_timisoara.json` (ofertele imobiliare reale din Timișoara)

### Pași de rulare
```powershell
# 1. Pornirea bazei de date PostgreSQL 16 + PostGIS 3.4 în Docker
docker compose up -d

# 2. Activarea mediului virtual și instalarea dependențelor
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 3. Inițializarea schemei, indecșilor GIST și popularea datelor pentru Timișoara
python -m modul_1_postgis.seed_timisoara

# 4. Demonstrație CLI și rulare teste Modul 1
python -m modul_1_postgis.cli_demo
pytest
```

> **Notă utilă pentru Modulul 2 (`modul_2_grafuri`):** La prima rulare, `seed_timisoara` decupează automat din `romania.osm.pbf` (~314 MB) fișierul `data/timisoara.osm.pbf` (~5–8 MB, calea `TIMISOARA_CLIP_PBF_PATH` din `core.config`), pe care îl puteți folosi direct pentru construirea rapidă offline a rețelei pietonale în NetworkX!

---

## 2. Integrarea Modulelor 1–4 cu Interfața PyQt

| Modul | Responsabilitate | Ce consumă | Ce expune către restul echipei |
| :--- | :--- | :--- | :--- |
| **`core/`** | Configurări, conexiune Docker PostGIS, contracte | `.env` (opțional; implicit conectat la Docker) | `get_engine()`, `read_postgis_gdf()`, `SpatialMetrics`, `IsochroneResult`, `EnvironmentAndPriceResult` |
| **`modul_1_postgis/`** | Tabele PostGIS, indecși `GIST`, Intersecție, Buffer, Distance Join | `raw_data/counties.gpkg` (`EPSG:3844`) + `raw_data/romania.osm.pbf` (`EPSG:4326`) + `raw_data/*.json` (oferte reale curățate în UAT Timișoara, `[600, 5000]` EUR/$\text{m}^2$) | `analyze_location(lat, lon)` $\rightarrow$ `SpatialMetrics`<br/>`get_neighborhood_choropleth_geojson()` $\rightarrow$ GeoJSON<br/>`get_listings_geojson()` $\rightarrow$ GeoJSON<br/>`get_ml_training_features()` $\rightarrow$ `DataFrame` pt. ML (inclusiv `dist_center_m`) |
| **`modul_2_grafuri/`** | Rețea pietonală NetworkX + Izocrone 5, 10, 15 min | `data/timisoara.osm.pbf` | `compute_isochrones(lat, lon)` $\rightarrow$ `IsochroneResult` |
| **`modul_3_raster_ml/`** | Calcul NDVI cu Rasterio + Regresie preț/$\text{m}^2$ (`LinearRegression` / `RandomForestRegressor`) | GeoTIFF Timișoara + `get_ml_training_features()` din Modulul 1 + scor accesibilitate din Modulul 2 | `evaluate_environment_and_price(lat, lon, ...)` $\rightarrow$ `EnvironmentAndPriceResult` |
| **`modul_4_ui_api/`** | Interfață PyQt cu slider-e ponderi, API meteo/aer, hartă Choropleth și export raport | Funcțiile Python din Modulele 1, 2 și 3 + API extern Meteo/AQI | Aplicația finală desktop PyQt + Raport PDF/HTML |
