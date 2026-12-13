from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Tuple


@dataclass
class WeatherAlert:
    # weather alert affecting travel speed
    severity: str  # ex: "Normal", "Cod Galben", "Cod Portocaliu"
    description: str
    speed_factor: float = 1.0  # multiplicator viteză deplasare (ex: 0.7 la vreme severă)


@dataclass
class IncidentAlert:
    # incident report and location details
    incident_id: str
    title: str
    location: Tuple[float, float]  # (latitudine, longitudine)
    severity: str = "Mediu"
    blocked_road: bool = False
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class CrewUnit:
    # response crew state and position
    crew_id: str
    name: str
    location: Tuple[float, float]
    available: bool = True


@dataclass
class RoutePlan:
    # planned or rerouted path to an incident
    crew_id: str
    incident_id: str
    waypoints: List[Tuple[float, float]]
    estimated_minutes: float
    recalculated: bool = False