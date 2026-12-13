from typing import Dict, List, Optional

from modul_4_ui_api.mock_data.sample_data import (
    SAMPLE_CREWS,
    SAMPLE_INCIDENTS,
    SAMPLE_ROUTE,
    SAMPLE_WEATHER,
)
from modul_4_ui_api.models.entities import CrewUnit, IncidentAlert, RoutePlan, WeatherAlert


class DispatchRepository:
    # in-memory store for dispatch data during local runs
    def __init__(self) -> None:
        # initialize collections from mock sample data
        self._incidents: List[IncidentAlert] = list(SAMPLE_INCIDENTS)
        self._crews: List[CrewUnit] = list(SAMPLE_CREWS)
        self._routes: Dict[str, RoutePlan] = {SAMPLE_ROUTE.incident_id: SAMPLE_ROUTE}
        self._weather: WeatherAlert = SAMPLE_WEATHER

    def list_incidents(self) -> List[IncidentAlert]:
        # return a shallow copy of stored incidents
        return list(self._incidents)

    def add_incident(self, incident: IncidentAlert) -> IncidentAlert:
        # append a new incident alert to memory
        self._incidents.append(incident)
        return incident

    def list_crews(self) -> List[CrewUnit]:
        # return a shallow copy of response crews
        return list(self._crews)

    def get_crew(self, crew_id: str) -> Optional[CrewUnit]:
        # find crew by id or return none
        return next((crew for crew in self._crews if crew.crew_id == crew_id), None)

    def set_crew_availability(self, crew_id: str, available: bool) -> Optional[CrewUnit]:
        # update crew availability flag if found
        crew = self.get_crew(crew_id)
        if crew:
            crew.available = available
        return crew

    def get_route(self, incident_id: str) -> Optional[RoutePlan]:
        # look up route plan by incident id
        return self._routes.get(incident_id)

    def save_route(self, route: RoutePlan) -> RoutePlan:
        # save or replace route plan for an incident
        self._routes[route.incident_id] = route
        return route

    def get_weather_alert(self) -> WeatherAlert:
        # return current active weather alert
        return self._weather

    def set_weather_alert(self, alert: WeatherAlert) -> WeatherAlert:
        # update active weather alert in memory
        self._weather = alert
        return self._weather