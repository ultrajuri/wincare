"""PySide6 desktop UI for the WinCare read-only inventory."""

import sqlite3
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .domain import InstalledApplication, ScanSource, applications_to_csv
from .inventory import scan_inventory
from .storage import save_snapshot
from .winget import check_winget


class InventoryWorker(QThread):
    finished_scan = Signal(object, object)
    failed = Signal(str)

    def run(self):
        try:
            result, applications = scan_inventory()
            self.finished_scan.emit(result, applications)
        except (OSError, RuntimeError, ValueError) as exc:
            self.failed.emit(f"Inventarscan fehlgeschlagen: {exc}")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("WinCare 0.1 | Softwareinventar")
        self.resize(1100, 680)
        self.applications: list[InstalledApplication] = []
        self.worker = None

        root = QWidget()
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)

        nav = QWidget()
        nav_layout = QVBoxLayout(nav)
        nav_layout.setContentsMargins(8, 8, 8, 8)
        nav_layout.setSpacing(4)
        nav.setFixedWidth(150)
        labels = ["Dashboard", "Anwendungen", "Updates", "Nicht verwaltet", "Aufräumen", "Verlauf", "Einstellungen"]
        self.nav_buttons = []
        for index, label in enumerate(labels):
            button = QPushButton(label)
            button.setCheckable(True)
            button.clicked.connect(lambda _checked=False, i=index: self.pages.setCurrentIndex(i))
            nav_layout.addWidget(button)
            self.nav_buttons.append(button)
        nav_layout.addStretch()

        self.pages = QStackedWidget()
        self.pages.addWidget(self._dashboard_page())
        self.pages.addWidget(self._applications_page())
        for label in ("Updates", "Nicht verwaltet", "Aufräumen", "Verlauf", "Einstellungen"):
            page = QWidget()
            page_layout = QVBoxLayout(page)
            page_layout.addWidget(QLabel(label))
            if label in ("Updates", "Nicht verwaltet", "Aufräumen"):
                page_layout.addWidget(QLabel("Diese Ansicht ist in v0.1 nur lesend bzw. noch nicht freigeschaltet."))
            page_layout.addStretch()
            self.pages.addWidget(page)
        self.nav_buttons[0].setChecked(True)
        for button in self.nav_buttons:
            button.clicked.connect(self._sync_nav)

        layout.addWidget(nav)
        layout.addWidget(self.pages)
        self.setCentralWidget(root)

    def _dashboard_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        title = QLabel("WinCare | Softwareinventar")
        title.setStyleSheet("font-size: 22px; font-weight: bold;")
        layout.addWidget(title)
        self.capture_label = QLabel("Erfassung noch nicht durchgeführt")
        self.capture_label.setObjectName("Erfassungszeit")
        self.count_label = QLabel("Anwendungen: unbekannt")
        self.source_label = QLabel("Datenqualität: unbekannt")
        layout.addWidget(self.count_label)
        layout.addWidget(self.capture_label)
        layout.addWidget(self.source_label)
        actions = QHBoxLayout()
        scan = QPushButton("Analysieren")
        scan.setAccessibleName("Inventar jetzt analysieren")
        scan.clicked.connect(self.start_scan)
        diagnose = QPushButton("WinGet-Verfügbarkeit prüfen")
        diagnose.clicked.connect(self.diagnose)
        actions.addWidget(scan)
        actions.addWidget(diagnose)
        layout.addLayout(actions)
        self.status_label = QLabel("Keine Änderung am System wird beim Scan durchgeführt.")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        layout.addStretch()
        return page

    def _applications_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        tools = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Name oder Hersteller suchen")
        self.search.setAccessibleName("Anwendungen suchen")
        self.search.textChanged.connect(self.refresh_table)
        self.source_filter = QComboBox()
        self.source_filter.addItems(["Alle Quellen", "WinGet", "Registry", "Keine Zuordnung"])
        self.source_filter.setAccessibleName("Nach Quelle filtern")
        self.source_filter.currentTextChanged.connect(self.refresh_table)
        export = QPushButton("CSV exportieren")
        export.clicked.connect(self.export_csv)
        tools.addWidget(self.search)
        tools.addWidget(self.source_filter)
        tools.addWidget(export)
        layout.addLayout(tools)

        splitter = QSplitter(Qt.Orientation.Vertical)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels([
            "Name", "Hersteller", "Installierte Version", "Verfügbare Version",
            "Quelle", "Zuordnungsstatus", "Unsicherheit",
        ])
        self.table.setSortingEnabled(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.itemSelectionChanged.connect(self.refresh_detail)
        splitter.addWidget(self.table)
        self.detail = QLabel("Wähle eine Anwendung für Details aus.")
        self.detail.setWordWrap(True)
        self.detail.setAccessibleName("Anwendungsdetails")
        splitter.addWidget(self.detail)
        layout.addWidget(splitter)
        return page

    def _sync_nav(self):
        for button in self.nav_buttons:
            button.setChecked(False)
        sender = self.sender()
        if sender in self.nav_buttons:
            sender.setChecked(True)

    def diagnose(self):
        result = check_winget()
        state = "bereit" if result.exit_code == 0 else "nicht bereit"
        self.status_label.setText(
            f"WinGet: {state} | {result.output or result.error}"
        )

    def start_scan(self):
        if self.worker is not None and self.worker.isRunning():
            return
        self.status_label.setText("Inventar wird erfasst; Oberfläche bleibt bedienbar...")
        self.worker = InventoryWorker()
        self.worker.finished_scan.connect(self.scan_finished)
        self.worker.failed.connect(self.scan_failed)
        self.worker.start()

    def scan_finished(self, result, applications):
        self.applications = applications
        try:
            captured = save_snapshot(applications)
            capture_text = f"Erfassungszeit: {captured}"
        except (OSError, sqlite3.Error) as exc:
            captured = "lokale Speicherung fehlgeschlagen"
            capture_text = f"Erfassungszeit: unbekannt ({exc})"
        self.capture_label.setText(capture_text)
        self.count_label.setText(f"Anwendungen: {len(applications)}")
        winget_count = sum(app.source == ScanSource.WINGET for app in applications)
        unknown_count = sum(app.source == ScanSource.NONE for app in applications)
        self.source_label.setText(
            f"Datenqualität: {winget_count} WinGet-Erkennungen, "
            f"{unknown_count} ohne Zuordnung"
        )
        if result.exit_code == 0:
            message = f"Inventar vollständig erfasst: {len(applications)} Einträge."
        else:
            message = f"Teilscan: {result.error or 'WinGet-Inventar nicht vollständig verfügbar.'}"
        self.status_label.setText(message)
        self.refresh_table()
        self.pages.setCurrentIndex(1)
        self.nav_buttons[1].setChecked(True)

    def scan_failed(self, message):
        self.status_label.setText(message)

    def refresh_table(self):
        query = self.search.text().strip().casefold()
        source_filter = self.source_filter.currentText()
        filtered = []
        for app in self.applications:
            haystack = f"{app.display_name} {app.publisher or ''}".casefold()
            if query and query not in haystack:
                continue
            if source_filter == "WinGet" and app.source != ScanSource.WINGET:
                continue
            if source_filter == "Registry" and app.source != ScanSource.REGISTRY:
                continue
            if source_filter == "Keine Zuordnung" and app.source != ScanSource.NONE:
                continue
            filtered.append(app)

        self.table.setRowCount(len(filtered))
        for row, app in enumerate(filtered):
            values = [
                app.display_name,
                app.publisher or "unbekannt",
                app.installed_version or "unbekannt",
                app.available_version or "unbekannt",
                "WinGet" if app.source == ScanSource.WINGET else (
                    "Registry" if app.source == ScanSource.REGISTRY else "keine Zuordnung"
                ),
                "WinGet-Zuordnung" if app.source == ScanSource.WINGET else "keine WinGet-Zuordnung",
                app.uncertainty,
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                item.setAccessibleText(value)
                self.table.setItem(row, column, item)
        self.table.resizeColumnsToContents()
        self.table.resizeRowsToContents()

    def refresh_detail(self):
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return
        name = self.table.item(rows[0].row(), 0).text()
        app = next((item for item in self.applications if item.display_name == name), None)
        if app is None:
            return
        self.detail.setText(
            f"{app.display_name}\n"
            f"Hersteller: {app.publisher or 'unbekannt'}\n"
            f"Installierte Version: {app.installed_version or 'unbekannt'}\n"
            f"Paket-ID: {app.package_id or 'unbekannt'}\n"
            f"Quelle: {app.source.value}\n"
            f"Unsicherheit: {app.uncertainty}"
        )

    def export_csv(self):
        query = self.search.text().strip().casefold()
        source_filter = self.source_filter.currentText()
        visible = []
        for app in self.applications:
            haystack = f"{app.display_name} {app.publisher or ''}".casefold()
            if query and query not in haystack:
                continue
            if source_filter == "WinGet" and app.source != ScanSource.WINGET:
                continue
            if source_filter == "Registry" and app.source != ScanSource.REGISTRY:
                continue
            if source_filter == "Keine Zuordnung" and app.source != ScanSource.NONE:
                continue
            visible.append(app)
        if not visible:
            self.status_label.setText("Keine sichtbaren Anwendungen zum Exportieren.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Inventar als CSV speichern", "wincare-inventar.csv", "CSV-Dateien (*.csv)"
        )
        if not path:
            return
        csv_text = applications_to_csv(visible)
        Path(path).write_text(csv_text, encoding="utf-8-sig", newline="")
        self.status_label.setText(f"CSV exportiert: {path}")


def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
