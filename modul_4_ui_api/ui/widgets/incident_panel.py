from typing import Callable, List, Optional

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from modul_4_ui_api.models.entities import CrewUnit


class IncidentPanelWidget(QWidget):
    # widget for creating incident alerts and assigning response crews
    incident_submitted = pyqtSignal(str, str, float, float, str, bool)
    crew_assign_requested = pyqtSignal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        # initialize panel and build child controls
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self) -> None:
        # create vertical container layout without outer margins
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # incident alert form group
        incident_group = QGroupBox("1. Alertă Incident")
        inc_form = QFormLayout(incident_group)

        # incident id and description inputs
        self.txt_inc_id = QLineEdit("INC-003")
        self.txt_inc_title = QLineEdit("Avarie conductă / blocaj stradal")

        # latitude and longitude coordinate spinners
        self.spin_lat = QDoubleSpinBox()
        self.spin_lat.setDecimals(4)
        self.spin_lat.setRange(-90.0, 90.0)
        self.spin_lat.setValue(44.4380)

        self.spin_lon = QDoubleSpinBox()
        self.spin_lon.setDecimals(4)
        self.spin_lon.setRange(-180.0, 180.0)
        self.spin_lon.setValue(26.1040)

        # severity selector and road blockage checkbox
        self.combo_severity = QComboBox()
        self.combo_severity.addItems(["Scăzut", "Mediu", "Ridicat", "Critic"])
        self.combo_severity.setCurrentText("Ridicat")

        self.chk_blocked = QCheckBox("Drum blocat pe rută")
        self.chk_blocked.setChecked(True)

        # submit button for incident creation and weather check
        self.btn_create_inc = QPushButton("Creează alertă & verifică meteo")
        self.btn_create_inc.clicked.connect(self._emit_incident)

        # attach form rows to incident group
        inc_form.addRow("ID Incident:", self.txt_inc_id)
        inc_form.addRow("Descriere:", self.txt_inc_title)
        inc_form.addRow("Latitudine:", self.spin_lat)
        inc_form.addRow("Longitudine:", self.spin_lon)
        inc_form.addRow("Severitate:", self.combo_severity)
        inc_form.addRow("", self.chk_blocked)
        inc_form.addRow(self.btn_create_inc)
        layout.addWidget(incident_group)

        # crew assignment group
        crew_group = QGroupBox("2. Asignare Echipaj")
        crew_layout = QVBoxLayout(crew_group)

        # crew dropdown row with transparent label style
        row = QHBoxLayout()
        lbl_crew = QLabel("Echipaj:")
        lbl_crew.setStyleSheet("background-color: transparent; border: none; color: #cbd5e1;")
        row.addWidget(lbl_crew)
        self.combo_crews = QComboBox()
        row.addWidget(self.combo_crews)
        crew_layout.addLayout(row)

        # assign crew action button
        self.btn_assign = QPushButton("Asignează echipaj")
        self.btn_assign.clicked.connect(self._emit_assign_crew)
        crew_layout.addWidget(self.btn_assign)

        layout.addWidget(crew_group)

    def set_crews(self, crews: List[CrewUnit]) -> None:
        # populate crew dropdown with availability status
        self.combo_crews.clear()
        for crew in crews:
            status = "Disponibil" if crew.available else "În misiune"
            self.combo_crews.addItem(f"{crew.crew_id} — {crew.name} ({status})", crew.crew_id)

    def selected_crew_id(self) -> Optional[str]:
        # return id of currently selected crew
        return self.combo_crews.currentData()

    def is_blocked_checked(self) -> bool:
        # check whether road blockage option is selected
        return self.chk_blocked.isChecked()

    def _emit_incident(self) -> None:
        # collect form values and emit incident signal
        inc_id = self.txt_inc_id.text().strip() or "INC-NEW"
        title = self.txt_inc_title.text().strip() or "Incident nou"
        self.incident_submitted.emit(
            inc_id,
            title,
            self.spin_lat.value(),
            self.spin_lon.value(),
            self.combo_severity.currentText(),
            self.chk_blocked.isChecked(),
        )

    def _emit_assign_crew(self) -> None:
        # emit selected crew id for assignment
        crew_id = self.selected_crew_id()
        if crew_id:
            self.crew_assign_requested.emit(crew_id)