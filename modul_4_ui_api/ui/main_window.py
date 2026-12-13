from typing import Optional, Tuple

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from modul_4_ui_api.controllers.dispatch_controller import DispatchController
from modul_4_ui_api.models.entities import CrewUnit, IncidentAlert, RoutePlan
from modul_4_ui_api.ui.theme import MODERN_QSS
from modul_4_ui_api.ui.widgets.incident_panel import IncidentPanelWidget
from modul_4_ui_api.ui.widgets.map_canvas import MapCanvasWidget
from modul_4_ui_api.ui.widgets.route_weather_panel import RouteWeatherPanelWidget


class DispatchMainWindow(QMainWindow):
    # main dispatch window assembling panels, map canvas, and controller actions
    def __init__(self, controller: DispatchController) -> None:
        # store controller reference and initialize window layout and state
        super().__init__()
        self._controller = controller
        self._current_incident_id: Optional[str] = None
        self._current_route: Optional[RoutePlan] = None

        self.setWindowTitle("PropScore GIS — Modul 4: Dispecerat, Meteo & Hartă")
        self.resize(1160, 740)
        self.setStyleSheet(MODERN_QSS)
        self._build_ui()
        self._refresh_state()

    def _build_ui(self) -> None:
        # build top header bar, split panels, event log, and map card
        central = QWidget()
        self.setCentralWidget(central)
        outer_layout = QVBoxLayout(central)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        # top header bar with app title, subtitle, and status badge
        top_bar = QFrame()
        top_bar.setObjectName("TopBar")
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(16, 10, 16, 10)

        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        lbl_title = QLabel("PropScore GIS • Centru de Dispecerat")
        lbl_title.setObjectName("AppTitle")
        lbl_sub = QLabel("Gestionare incidente, asignare echipaje, rute la blocaj, meteo & raportare")
        lbl_sub.setObjectName("AppSubtitle")
        title_box.addWidget(lbl_title)
        title_box.addWidget(lbl_sub)

        self.lbl_badge = QLabel("MODUL 4 • LIVE")
        self.lbl_badge.setObjectName("StatusBadge")

        top_layout.addLayout(title_box)
        top_layout.addStretch()
        top_layout.addWidget(self.lbl_badge)
        outer_layout.addWidget(top_bar)

        # main horizontal split between controls and interactive map
        content_widget = QWidget()
        main_layout = QHBoxLayout(content_widget)
        main_layout.setContentsMargins(12, 12, 12, 12)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        main_layout.addWidget(splitter)

        # left column containing incident panel, route/weather panel, and log box
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 6, 0)
        left_layout.setSpacing(8)

        # instantiate modular widgets and apply button theme variants
        self.incident_panel = IncidentPanelWidget()
        self.incident_panel.btn_assign.setObjectName("SecondaryButton")
        self.route_weather_panel = RouteWeatherPanelWidget()
        self.route_weather_panel.btn_reroute.setObjectName("WarningButton")
        self.route_weather_panel.btn_export.setObjectName("SuccessButton")

        # connect widget signals to main window handlers
        self.incident_panel.incident_submitted.connect(self._on_create_incident)
        self.incident_panel.crew_assign_requested.connect(self._on_assign_crew)
        self.route_weather_panel.recalculate_requested.connect(self._on_recalculate_route)
        self.route_weather_panel.export_requested.connect(self._on_export_report)

        left_layout.addWidget(self.incident_panel)
        left_layout.addWidget(self.route_weather_panel)

        # read-only dispatch event log
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setMaximumHeight(115)
        self.log_box.setPlaceholderText("Jurnal evenimente dispecerat...")
        left_layout.addWidget(self.log_box)

        splitter.addWidget(left_widget)

        # right card holding map header, zoom buttons, and map canvas
        right_card = QFrame()
        right_card.setStyleSheet(
            "QFrame { background-color: #1e293b; border: 1px solid #334155; border-radius: 10px; }"
        )
        right_layout = QVBoxLayout(right_card)
        right_layout.setContentsMargins(12, 12, 12, 12)
        right_layout.setSpacing(8)

        header_row = QHBoxLayout()
        lbl_map = QLabel("HARTĂ INTERACTIVĂ INTERVENȚIE")
        lbl_map.setStyleSheet("color: #38bdf8; font-weight: 700; font-size: 12px; border: none;")
        header_row.addWidget(lbl_map)
        header_row.addStretch()

        # zoom in and zoom out controls for the map canvas
        btn_zoom_in = QPushButton("+")
        btn_zoom_in.setObjectName("SecondaryButton")
        btn_zoom_in.setFixedSize(34, 30)
        btn_zoom_in.clicked.connect(lambda: self.map_canvas.change_zoom(1.25))

        btn_zoom_out = QPushButton("-")
        btn_zoom_out.setObjectName("SecondaryButton")
        btn_zoom_out.setFixedSize(34, 30)
        btn_zoom_out.clicked.connect(lambda: self.map_canvas.change_zoom(0.8))

        header_row.addWidget(btn_zoom_in)
        header_row.addWidget(btn_zoom_out)
        right_layout.addLayout(header_row)

        self.map_canvas = MapCanvasWidget()
        self.map_canvas.setStyleSheet("border-radius: 8px; border: 1px solid #334155;")
        right_layout.addWidget(self.map_canvas)

        splitter.addWidget(right_card)
        splitter.setSizes([470, 670])

        outer_layout.addWidget(content_widget)

    def _log(self, message: str) -> None:
        # append a status line to the dispatch log
        self.log_box.append(message)

    def _refresh_state(self) -> None:
        # sync panels with current repository and active incident state
        incidents, crews, weather = self._controller.get_state_summary()
        self.incident_panel.set_crews(crews)
        self.route_weather_panel.set_weather_info(weather)
        self.route_weather_panel.set_route_info(self._current_route)

        if incidents and not self._current_incident_id:
            self._current_incident_id = incidents[-1].incident_id

    def _get_selected_crew_location(self) -> Optional[Tuple[float, float]]:
        # return coordinates of the currently selected crew
        crew_id = self.incident_panel.selected_crew_id()
        if not crew_id:
            return None
        _, crews, _ = self._controller.get_state_summary()
        crew: Optional[CrewUnit] = next((c for c in crews if c.crew_id == crew_id), None)
        return crew.location if crew else None

    def _on_create_incident(
        self,
        inc_id: str,
        title: str,
        lat: float,
        lon: float,
        severity: str,
        blocked: bool,
    ) -> None:
        # create incident alert, refresh weather, and update map marker
        incident = self._controller.create_incident_alert(
            incident_id=inc_id,
            title=title,
            location=(lat, lon),
            severity=severity,
            blocked_road=blocked,
        )
        self._current_incident_id = incident.incident_id
        _, _, weather = self._controller.get_state_summary()
        self.route_weather_panel.set_weather_info(weather)

        self.map_canvas.update_map(
            incident_loc=incident.location,
            crew_loc=self._get_selected_crew_location(),
            waypoints=self._current_route.waypoints if self._current_route else [],
            recalculated=self._current_route.recalculated if self._current_route else False,
        )
        self._log(f"Alertă {incident.incident_id} creată ({incident.location}) | Meteo: {weather.severity}.")

    def _on_assign_crew(self, crew_id: str) -> None:
        # assign selected crew to active incident and compute route
        if not self._current_incident_id:
            QMessageBox.warning(self, "Atenție", "Creează mai întâi o alertă de incident.")
            return

        crew, route = self._controller.assign_crew_and_plan_route(
            incident_id=self._current_incident_id,
            crew_id=crew_id,
            force_recalculate=self.incident_panel.is_blocked_checked(),
        )
        if not crew or not route:
            QMessageBox.warning(self, "Eroare", "Nu s-a putut asigna echipajul selectat.")
            return

        self._current_route = route
        self._sync_route_and_map(route, crew)
        self._log(f"Echipaj {crew.crew_id} asignat | Timp estimat: {route.estimated_minutes} min.")

    def _on_recalculate_route(self) -> None:
        # recalculate route for current incident due to road blockage
        if not self._current_incident_id:
            QMessageBox.warning(self, "Atenție", "Nu există un incident activ.")
            return

        route = self._controller.recalculate_route_for_blockage(self._current_incident_id)
        if not route:
            QMessageBox.warning(self, "Atenție", "Asignează mai întâi un echipaj pentru a calcula ruta.")
            return

        self._current_route = route
        _, crews, _ = self._controller.get_state_summary()
        crew = next((c for c in crews if c.crew_id == route.crew_id), None)
        self._sync_route_and_map(route, crew)
        self._log(f"Rută recalculată la blocaj | Timp estimat: {route.estimated_minutes} min.")

    def _sync_route_and_map(self, route: RoutePlan, crew: Optional[CrewUnit]) -> None:
        # refresh route label, map geometry, and crew/state summary
        self.route_weather_panel.set_route_info(route)
        incidents, _, _ = self._controller.get_state_summary()
        inc: Optional[IncidentAlert] = next(
            (i for i in incidents if i.incident_id == self._current_incident_id), None
        )
        self.map_canvas.update_map(
            incident_loc=inc.location if inc else None,
            crew_loc=crew.location if crew else None,
            waypoints=route.waypoints,
            recalculated=route.recalculated,
        )
        self._refresh_state()

    def _on_export_report(self, file_format: str) -> None:
        # generate report file and optionally save it to a chosen path
        if not self._current_incident_id:
            QMessageBox.warning(self, "Atenție", "Nu există un incident selectat pentru raport.")
            return

        exported_path = self._controller.export_report(self._current_incident_id, file_format=file_format)
        if not exported_path:
            QMessageBox.warning(self, "Eroare", "Nu s-a putut exporta raportul.")
            return

        saved_to, _ = QFileDialog.getSaveFileName(
            self,
            "Salvează raport incident",
            str(exported_path),
            "JSON (*.json);;Text (*.txt)",
        )
        final_path = saved_to or str(exported_path)
        if saved_to and saved_to != str(exported_path):
            with open(exported_path, "rb") as src, open(saved_to, "wb") as dst:
                dst.write(src.read())

        self._log(f"Raport salvat: {final_path}")