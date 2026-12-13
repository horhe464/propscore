import json
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple

from modul_4_ui_api.models.entities import CrewUnit, IncidentAlert, RoutePlan, WeatherAlert


class RouteService:
    # computes initial or rerouted paths adjusted by weather speed
    def compute_or_recalculate_route(
        self,
        crew: CrewUnit,
        incident: IncidentAlert,
        weather: WeatherAlert,
        existing_route: Optional[RoutePlan] = None,
        force_recalculate: bool = False,
    ) -> RoutePlan:
        # check whether a new detour route is required
        needs_reroute = force_recalculate or incident.blocked_road or existing_route is None
        base_minutes = existing_route.estimated_minutes if existing_route else 15.0

        if needs_reroute:
            # simulated intermediate waypoint to bypass a road blockage
            detour_point: Tuple[float, float] = (
                (crew.location[0] + incident.location[0]) / 2.0 + 0.002,
                (crew.location[1] + incident.location[1]) / 2.0 - 0.002,
            )
            waypoints: List[Tuple[float, float]] = [
                crew.location,
                detour_point,
                incident.location,
            ]
            # extra travel time added for taking a detour
            base_minutes = base_minutes * 1.15 if existing_route else 17.0
            recalculated = True
        else:
            # reuse existing waypoints when no reroute is needed
            waypoints = existing_route.waypoints if existing_route else [crew.location, incident.location]
            recalculated = False

        # clamp speed factor and scale estimated travel duration
        safe_speed_factor = max(weather.speed_factor, 0.2)
        adjusted_minutes = round(base_minutes / safe_speed_factor, 1)

        return RoutePlan(
            crew_id=crew.crew_id,
            incident_id=incident.incident_id,
            waypoints=waypoints,
            estimated_minutes=adjusted_minutes,
            recalculated=recalculated,
        )


class ReportService:
    # exports incident dispatch summaries to json or text files
    def __init__(self, output_dir: str = "modul_4_ui_api/reports") -> None:
        # resolve target directory for generated reports
        self._output_dir = Path(output_dir)

    def export_incident_report(
        self,
        incident: IncidentAlert,
        crew: Optional[CrewUnit],
        route: Optional[RoutePlan],
        weather: WeatherAlert,
        file_format: str = "json",
    ) -> Path:
        # ensure output folder exists and build timestamped file path
        self._output_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        ext = "txt" if file_format.lower() == "txt" else "json"
        file_path = self._output_dir / f"raport_{incident.incident_id}_{timestamp}.{ext}"

        # assemble structured report payload from current dispatch entities
        payload = {
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "incident": {
                "id": incident.incident_id,
                "title": incident.title,
                "location": incident.location,
                "severity": incident.severity,
                "blocked_road": incident.blocked_road,
            },
            "crew": {
                "id": crew.crew_id,
                "name": crew.name,
                "location": crew.location,
                "available": crew.available,
            }
            if crew
            else None,
            "route": {
                "estimated_minutes": route.estimated_minutes,
                "recalculated": route.recalculated,
                "waypoints": route.waypoints,
            }
            if route
            else None,
            "weather": {
                "severity": weather.severity,
                "description": weather.description,
                "speed_factor": weather.speed_factor,
            },
        }

        if ext == "txt":
            # write human-readable text report
            lines = [
                f"RAPORT INCIDENT - {incident.incident_id}",
                f"Data generarii: {payload['generated_at']}",
                f"Titlu: {incident.title} | Severitate: {incident.severity} | Blocaj: {incident.blocked_road}",
                f"Coordonate incident: {incident.location}",
                f"Echipaj asignat: {crew.name} ({crew.crew_id})" if crew else "Echipaj asignat: Niciunul",
                f"Timp estimat: {route.estimated_minutes} min (recalculat: {route.recalculated})" if route else "Ruta: Indisponibila",
                f"Meteo: {weather.severity} - {weather.description}",
            ]
            file_path.write_text("\n".join(lines), encoding="utf-8")
        else:
            # write formatted json report
            file_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

        return file_path