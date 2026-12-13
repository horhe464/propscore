import sys

from PyQt6.QtWidgets import QApplication

from modul_4_ui_api.controllers.dispatch_controller import DispatchController
from modul_4_ui_api.mock_data.sample_data import SAMPLE_WEATHER
from modul_4_ui_api.repositories.dispatch_repository import DispatchRepository
from modul_4_ui_api.services.route_and_report_service import ReportService, RouteService
from modul_4_ui_api.services.weather_service import WeatherService
from modul_4_ui_api.ui.main_window import DispatchMainWindow


def main() -> None:
    # create qt application and wire repository, services, controller, and ui
    app = QApplication(sys.argv)
    repo = DispatchRepository()
    weather_svc = WeatherService(fallback_alert=SAMPLE_WEATHER)
    route_svc = RouteService()
    report_svc = ReportService()
    controller = DispatchController(repo, weather_svc, route_svc, report_svc)

    # show main dispatch window and start event loop
    window = DispatchMainWindow(controller)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    # run entry point when executed directly as a script
    main()