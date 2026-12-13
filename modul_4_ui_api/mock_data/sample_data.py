from modul_4_ui_api.models.entities import CrewUnit, IncidentAlert, RoutePlan, WeatherAlert

# sample incidents used for local testing
SAMPLE_INCIDENTS = [
    IncidentAlert(
        incident_id="INC-001",
        title="Avarie rețea apă / blocaj parțial",
        location=(44.4350, 26.1025),
        severity="Ridicat",
        blocked_road=True,
    ),
]

# sample response crews available for dispatch
SAMPLE_CREWS = [
    CrewUnit(crew_id="EQ-1", name="Echipaj Intervenție Nord", location=(44.4500, 26.0950), available=True),
    CrewUnit(crew_id="EQ-2", name="Echipaj Intervenție Centru", location=(44.4300, 26.1000), available=True),
]

# fallback weather alert when live api is unavailable
SAMPLE_WEATHER = WeatherAlert(
    severity="Cod Galben",
    description="Ploaie moderată și vânt — viteza de deplasare estimată la 80%",
    speed_factor=0.8,
)

# initial mock route plan for testing
SAMPLE_ROUTE = RoutePlan(
    crew_id="EQ-2",
    incident_id="INC-001",
    waypoints=[(44.4300, 26.1000), (44.4325, 26.1010), (44.4350, 26.1025)],
    estimated_minutes=12.0,
    recalculated=False,
)