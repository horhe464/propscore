import json
from typing import Tuple
from urllib.error import URLError
from urllib.request import urlopen

from modul_4_ui_api.models.entities import WeatherAlert


class WeatherService:
    # fetches live weather data and maps it to travel speed factors
    def __init__(self, fallback_alert: WeatherAlert) -> None:
        # store fallback alert used when network requests fail
        self._fallback_alert = fallback_alert

    def fetch_alert_for_location(self, lat: float, lon: float) -> WeatherAlert:
        # build open-meteo forecast request for given coordinates
        url = (
            f"https://api.open-meteo.com/v1/forecast"
            f"?latitude={lat}&longitude={lon}&current=temperature_2m,precipitation,wind_speed_10m,weather_code"
        )
        try:
            # request current weather metrics with a short timeout
            with urlopen(url, timeout=3) as response:
                data = json.loads(response.read().decode("utf-8"))
            current = data.get("current", {})
            wind = float(current.get("wind_speed_10m", 0.0))
            precip = float(current.get("precipitation", 0.0))
            return self._evaluate_weather(wind, precip)
        except (URLError, TimeoutError, ValueError, KeyError):
            # fall back to mock alert on network or parsing errors
            return self._fallback_alert

    def _evaluate_weather(self, wind_kmh: float, precip_mm: float) -> WeatherAlert:
        # build weather alert object from wind and precipitation
        severity, speed_factor = self._classify_conditions(wind_kmh, precip_mm)
        description = (
            f"Vânt: {wind_kmh:.1f} km/h, Precipitații: {precip_mm:.1f} mm "
            f"(multiplicator viteză: {speed_factor:.2f})"
        )
        return WeatherAlert(
            severity=severity,
            description=description,
            speed_factor=speed_factor,
        )

    @staticmethod
    def _classify_conditions(wind_kmh: float, precip_mm: float) -> Tuple[str, float]:
        # map severe weather thresholds to alert level and speed factor
        if wind_kmh >= 50 or precip_mm >= 10:
            return "Cod Portocaliu", 0.65
        if wind_kmh >= 30 or precip_mm >= 2:
            return "Cod Galben", 0.80
        return "Normal", 1.00