from typing import List, Optional, Tuple

from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QWidget


class MapCanvasWidget(QWidget):
    # custom widget rendering map grid, route path, markers, and legend
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        # initialize map state and minimum canvas size
        super().__init__(parent)
        self.setMinimumSize(420, 360)
        self._incident_loc: Optional[Tuple[float, float]] = None
        self._crew_loc: Optional[Tuple[float, float]] = None
        self._waypoints: List[Tuple[float, float]] = []
        self._recalculated: bool = False
        self._zoom: float = 1.0

    def update_map(
        self,
        incident_loc: Optional[Tuple[float, float]],
        crew_loc: Optional[Tuple[float, float]],
        waypoints: List[Tuple[float, float]],
        recalculated: bool = False,
    ) -> None:
        # update map coordinates and trigger a repaint
        self._incident_loc = incident_loc
        self._crew_loc = crew_loc
        self._waypoints = waypoints
        self._recalculated = recalculated
        self.update()

    def change_zoom(self, factor: float) -> None:
        # clamp zoom multiplier within allowed bounds and redraw
        self._zoom = max(0.6, min(2.5, self._zoom * factor))
        self.update()

    def _to_canvas(self, lat: float, lon: float) -> Tuple[float, float]:
        # convert geographic coordinates to local widget pixel coordinates
        base_lat, base_lon = 44.4350, 26.1025
        scale = 18000.0 * self._zoom
        cx = self.width() / 2.0 + (lon - base_lon) * scale
        cy = self.height() / 2.0 - (lat - base_lat) * scale
        return cx, cy

    def paintEvent(self, event) -> None:  # noqa: N802
        # draw dark background, grid lines, route, markers, and legend
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # fill map background and draw regular grid lines
        painter.fillRect(self.rect(), QColor("#1e242b"))
        painter.setPen(QPen(QColor("#323c46"), 1))
        for x in range(0, self.width(), 40):
            painter.drawLine(x, 0, x, self.height())
        for y in range(0, self.height(), 40):
            painter.drawLine(0, y, self.width(), y)

        # draw route segments in amber if rerouted or cyan otherwise
        if len(self._waypoints) >= 2:
            route_color = QColor("#f59e0b") if self._recalculated else QColor("#38bdf8")
            painter.setPen(QPen(route_color, 3))
            for i in range(len(self._waypoints) - 1):
                p1 = self._to_canvas(*self._waypoints[i])
                p2 = self._to_canvas(*self._waypoints[i + 1])
                painter.drawLine(int(p1[0]), int(p1[1]), int(p2[0]), int(p2[1]))

        # draw green marker and label for assigned crew
        if self._crew_loc:
            x, y = self._to_canvas(*self._crew_loc)
            painter.setBrush(QColor("#22c55e"))
            painter.setPen(QPen(QColor("#ffffff"), 2))
            painter.drawEllipse(int(x) - 8, int(y) - 8, 16, 16)
            painter.drawText(int(x) + 12, int(y) + 4, "Echipaj")

        # draw red marker and label for incident location
        if self._incident_loc:
            x, y = self._to_canvas(*self._incident_loc)
            painter.setBrush(QColor("#ef4444"))
            painter.setPen(QPen(QColor("#ffffff"), 2))
            painter.drawEllipse(int(x) - 9, int(y) - 9, 18, 18)
            painter.drawText(int(x) + 12, int(y) + 4, "Incident")

        # draw semi-transparent legend card in top-left corner
        legend_rect = self.rect().adjusted(10, 10, -self.width() + 175, -self.height() + 92)
        painter.setBrush(QColor(15, 23, 42, 210))
        painter.setPen(QPen(QColor("#334155"), 1))
        painter.drawRoundedRect(legend_rect, 6, 6)

        # legend entry for crew marker
        painter.setPen(QPen(QColor("#e2e8f0"), 1))
        painter.setBrush(QColor("#22c55e"))
        painter.drawEllipse(20, 22, 10, 10)
        painter.drawText(36, 31, "Echipaj")

        # legend entry for incident marker
        painter.setBrush(QColor("#ef4444"))
        painter.drawEllipse(20, 40, 10, 10)
        painter.drawText(36, 49, "Incident")

        # legend entry reflecting current route color and status
        route_color = QColor("#f59e0b") if self._recalculated else QColor("#38bdf8")
        painter.setPen(QPen(route_color, 3))
        painter.drawLine(18, 63, 32, 63)
        painter.setPen(QPen(QColor("#e2e8f0"), 1))
        painter.drawText(36, 67, "Rută recalculată" if self._recalculated else "Rută")