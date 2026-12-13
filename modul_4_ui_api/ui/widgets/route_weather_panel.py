from typing import Optional

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from modul_4_ui_api.models.entities import RoutePlan, WeatherAlert


class RouteWeatherPanelWidget(QWidget):
    # widget for route recalculation on blockage, weather alert display, and report export
    recalculate_requested = pyqtSignal()
    export_requested = pyqtSignal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        # initialize panel and build child groups
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self) -> None:
        # vertical layout holding route, weather, and report cards
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # route status and blockage recalculation controls
        route_group = QGroupBox("3. Rută & Blocaj")
        route_layout = QVBoxLayout(route_group)
        self.lbl_route_info = QLabel("Rută: necalculată")
        self.btn_reroute = QPushButton("Recalculează rută (blocaj)")
        self.btn_reroute.clicked.connect(self.recalculate_requested.emit)
        route_layout.addWidget(self.lbl_route_info)
        route_layout.addWidget(self.btn_reroute)
        layout.addWidget(route_group)

        # weather alert summary card
        weather_group = QGroupBox("4. Avertizare Meteo")
        weather_layout = QVBoxLayout(weather_group)
        self.lbl_weather = QLabel("Se încarcă...")
        self.lbl_weather.setWordWrap(True)
        weather_layout.addWidget(self.lbl_weather)
        layout.addWidget(weather_group)

        # incident report format selector and export trigger
        report_group = QGroupBox("5. Raport Incident")
        rep_row = QHBoxLayout(report_group)
        self.combo_format = QComboBox()
        self.combo_format.addItems(["json", "txt"])
        self.btn_export = QPushButton("Exportă raport")
        self.btn_export.clicked.connect(self._emit_export)
        rep_row.addWidget(self.combo_format)
        rep_row.addWidget(self.btn_export)
        layout.addWidget(report_group)

    def set_route_info(self, route: Optional[RoutePlan]) -> None:
        # update route duration and recalculation status label
        if not route:
            self.lbl_route_info.setText("Rută: necalculată")
            return
        recalc_text = "Da" if route.recalculated else "Nu"
        self.lbl_route_info.setText(
            f"Timp estimat: {route.estimated_minutes} min | Recalculată: {recalc_text}"
        )

    def set_weather_info(self, weather: WeatherAlert) -> None:
        # display current weather severity and description
        self.lbl_weather.setText(f"Stare: {weather.severity} | {weather.description}")

    def _emit_export(self) -> None:
        # emit chosen report format for export
        self.export_requested.emit(self.combo_format.currentText())