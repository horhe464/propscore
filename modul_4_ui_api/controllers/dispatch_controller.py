from pathlib import Path
from typing import List, Optional, Tuple

from modul_4_ui_api.models.entities import CrewUnit, IncidentAlert, RoutePlan, WeatherAlert
from modul_4_ui_api.repositories.dispatch_repository import DispatchRepository
from modul_4_ui_api.services.route_and_report_service import ReportService, RouteService
from modul_4_ui_api.services.weather_service import WeatherService


class DispatchController:
    # coordinates dispatch actions across repository and services
    def __init__(
        self,
        repository: DispatchRepository,
        weather_service: WeatherService,
        route_service: RouteService,
        report_service: ReportService,
    ) -> None:
        # store injected data and service dependencies
        self._repo = repository
        self._weather_service = weather_service
        self._route_service = route_service
        self._report_service = report_service

    def refresh_weather(self, lat: float, lon: float) -> WeatherAlert:
        # fetch weather alert for coordinates and save it
        alert = self._weather_service.fetch_alert_for_location(lat, lon)
        return self._repo.set_weather_alert(alert)

    def create_incident_alert(
        self,
        incident_id: str,
        title: str,
        location: Tuple[float, float],
        severity: str = "Ridicat",
        blocked_road: bool = False,
    ) -> IncidentAlert:
        # create incident, store it, and update weather
        incident = IncidentAlert(
            incident_id=incident_id,
            title=title,
            location=location,
            severity=severity,
            blocked_road=blocked_road,
        )
        self._repo.add_incident(incident)
        self.refresh_weather(location[0], location[1])
        return incident

    def assign_crew_and_plan_route(
        self,
        incident_id: str,
        crew_id: str,
        force_recalculate: bool = False,
    ) -> Tuple[Optional[CrewUnit], Optional[RoutePlan]]:
        # find target incident and crew unit
        incident = next(
            (item for item in self._repo.list_incidents() if item.incident_id == incident_id),
            None,
        )
        crew = self._repo.get_crew(crew_id)
        if not incident or not crew:
            return None, None

        # mark crew busy and compute route using current weather
        self._repo.set_crew_availability(crew.crew_id, False)
        weather = self._repo.get_weather_alert()
        existing_route = self._repo.get_route(incident.incident_id)

        route = self._route_service.compute_or_recalculate_route(
            crew=crew,
            incident=incident,
            weather=weather,
            existing_route=existing_route,
            force_recalculate=force_recalculate,
        )
        self._repo.save_route(route)
        return crew, route

    def recalculate_route_for_blockage(self, incident_id: str) -> Optional[RoutePlan]:
        # force route recalculation when a road blockage occurs
        incident = next(
            (item for item in self._repo.list_incidents() if item.incident_id == incident_id),
            None,
        )
        existing_route = self._repo.get_route(incident_id)
        if not incident or not existing_route:
            return None

        incident.blocked_road = True
        crew = self._repo.get_crew(existing_route.crew_id)
        if not crew:
            return None

        weather = self._repo.get_weather_alert()
        updated_route = self._route_service.compute_or_recalculate_route(
            crew=crew,
            incident=incident,
            weather=weather,
            existing_route=existing_route,
            force_recalculate=True,
        )
        return self._repo.save_route(updated_route)

    def export_report(self, incident_id: str, file_format: str = "json") -> Optional[Path]:
        # gather incident context and export report file
        incident = next(
            (item for item in self._repo.list_incidents() if item.incident_id == incident_id),
            None,
        )
        if not incident:
            return None

        route = self._repo.get_route(incident_id)
        crew = self._repo.get_crew(route.crew_id) if route else None
        weather = self._repo.get_weather_alert()

        return self._report_service.export_incident_report(
            incident=incident,
            crew=crew,
            route=route,
            weather=weather,
            file_format=file_format,
        )

    def get_state_summary(self) -> Tuple[List[IncidentAlert], List[CrewUnit], WeatherAlert]:
        # return current incidents, crews, and weather state
        return (
            self._repo.list_incidents(),
            self._repo.list_crews(),
            self._repo.get_weather_alert(),
        )