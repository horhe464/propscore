# dark slate qss stylesheet for the dispatch ui
MODERN_QSS = """
QMainWindow, QWidget {
    background-color: #0f172a;
    color: #e2e8f0;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 13px;
}

/* top header bar styling */
QFrame#TopBar {
    background-color: #111827;
    border-bottom: 1px solid #1e293b;
}

/* main window title label */
QLabel#AppTitle {
    font-size: 16px;
    font-weight: 700;
    color: #f8fafc;
}

/* subtitle label under app title */
QLabel#AppSubtitle {
    font-size: 12px;
    color: #94a3b8;
}

/* live module status pill badge */
QLabel#StatusBadge {
    background-color: #1e293b;
    color: #38bdf8;
    border: 1px solid #0284c7;
    border-radius: 10px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 600;
}

/* card container styling for grouped sections */
QGroupBox {
    background-color: #1e293b;
    border: 1px solid #334155;
    border-radius: 10px;
    margin-top: 12px;
    padding: 14px 12px 12px 12px;
    font-weight: 600;
    color: #f1f5f9;
}

/* uppercase accent title positioned on group border */
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px;
    padding: 0 6px;
    color: #38bdf8;
    font-size: 12px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}

/* dark inputs for text, numbers, and dropdowns */
QLineEdit, QDoubleSpinBox, QComboBox {
    background-color: #0f172a;
    color: #f8fafc;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 6px 8px;
    selection-background-color: #0284c7;
}

/* highlight border when an input has focus */
QLineEdit:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border: 1px solid #38bdf8;
}

/* clean dropdown arrow area */
QComboBox::drop-down {
    border: none;
    width: 22px;
}

/* checkbox spacing and label color */
QCheckBox {
    spacing: 8px;
    color: #cbd5e1;
}

/* unchecked box appearance */
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #475569;
    background-color: #0f172a;
}

/* checked box highlight */
QCheckBox::indicator:checked {
    background-color: #0ea5e9;
    border-color: #0ea5e9;
}

/* primary action button styling */
QPushButton {
    background-color: #2563eb;
    color: #ffffff;
    border: none;
    border-radius: 7px;
    padding: 8px 12px;
    font-weight: 600;
}

/* primary button hover state */
QPushButton:hover {
    background-color: #3b82f6;
}

/* primary button pressed state */
QPushButton:pressed {
    background-color: #1d4ed8;
}

/* secondary slate button variant */
QPushButton#SecondaryButton {
    background-color: #334155;
    color: #f1f5f9;
    border: 1px solid #475569;
}

/* secondary button hover state */
QPushButton#SecondaryButton:hover {
    background-color: #475569;
}

/* amber warning button for route recalculation */
QPushButton#WarningButton {
    background-color: #d97706;
    color: #ffffff;
}

/* warning button hover state */
QPushButton#WarningButton:hover {
    background-color: #f59e0b;
}

/* green success button for report export */
QPushButton#SuccessButton {
    background-color: #059669;
    color: #ffffff;
}

/* success button hover state */
QPushButton#SuccessButton:hover {
    background-color: #10b981;
}

/* monospace event log box */
QTextEdit {
    background-color: #111827;
    color: #cbd5e1;
    border: 1px solid #1e293b;
    border-radius: 8px;
    padding: 8px;
    font-family: "Consolas", monospace;
    font-size: 12px;
}

/* subtle divider between split panes */
QSplitter::handle {
    background-color: #1e293b;
    width: 2px;
}
"""