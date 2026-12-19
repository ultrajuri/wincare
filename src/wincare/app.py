"""Minimal read-only PySide6 UI for the initial repository."""
import sys
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QPushButton, QVBoxLayout, QWidget
from .winget import check_winget


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("WinCare 0.1 | Diagnose")
        self.resize(720, 400)
        content = QWidget()
        layout = QVBoxLayout(content)
        title = QLabel("WinCare | Softwareverwaltung")
        title.setStyleSheet("font-size: 22px; font-weight: bold;")
        self.status = QLabel("Nur-Lese-Prototyp. Noch kein vollständiger Inventarscan.")
        self.status.setWordWrap(True)
        button = QPushButton("WinGet-Verfügbarkeit prüfen")
        button.clicked.connect(self.diagnose)
        layout.addWidget(title)
        layout.addWidget(QLabel("Updates und Deinstallationen sind bewusst noch deaktiviert."))
        layout.addWidget(button)
        layout.addWidget(self.status)
        layout.addStretch()
        self.setCentralWidget(content)

    def diagnose(self):
        result = check_winget()
        self.status.setText(
            f"WinGet: {'bereit' if result.exit_code == 0 else 'nicht bereit'} | "
            f"{result.output or result.error}"
        )


def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
