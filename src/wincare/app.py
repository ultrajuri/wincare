"""Lightweight Windows desktop UI built with Tkinter and ttk."""

import queue
import sqlite3
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .domain import InstalledApplication, ScanSource, applications_to_csv
from .inventory import scan_inventory
from .storage import save_snapshot
from .winget import CommandResult, check_winget

COLORS = {
    "sidebar": "#172b4d",
    "sidebar_active": "#294a75",
    "background": "#f4f6fa",
    "surface": "#ffffff",
    "text": "#172b4d",
    "muted": "#66758a",
    "accent": "#1769aa",
    "border": "#dce3ed",
    "success": "#18794e",
}

NAV_ITEMS = (
    "Dashboard", "Anwendungen", "Updates", "Nicht verwaltet",
    "Aufräumen", "Verlauf", "Einstellungen",
)


def filter_applications(
    applications: list[InstalledApplication],
    query: str = "",
    source_filter: str = "Alle Quellen",
) -> list[InstalledApplication]:
    needle = query.strip().casefold()
    filtered = []
    for app in applications:
        haystack = f"{app.display_name} {app.publisher or ''}".casefold()
        if needle and needle not in haystack:
            continue
        if source_filter == "WinGet" and app.source != ScanSource.WINGET:
            continue
        if source_filter == "Registry" and app.source != ScanSource.REGISTRY:
            continue
        if source_filter == "Keine WinGet-Zuordnung" and app.source == ScanSource.WINGET:
            continue
        filtered.append(app)
    return filtered


class MainWindow:
    def __init__(self, root: tk.Tk | None = None):
        self.root = root or tk.Tk()
        self.root.title("WinCare | Softwareinventar")
        self.root.geometry("1180x760")
        self.root.minsize(900, 600)
        self.root.configure(bg=COLORS["background"])

        self.applications: list[InstalledApplication] = []
        self.has_scan = False
        self.events: queue.Queue[tuple] = queue.Queue()
        self.scan_thread: threading.Thread | None = None
        self.diagnose_thread: threading.Thread | None = None
        self.sort_column = "name"
        self.sort_reverse = False
        self.page = "Dashboard"

        self._configure_styles()
        self._build_shell()
        self.show_page("Dashboard")
        self.root.after(100, self._poll_events)

    def _configure_styles(self):
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")

        style.configure("TFrame", background=COLORS["background"])
        style.configure("Surface.TFrame", background=COLORS["surface"])
        style.configure(
            "TLabel", background=COLORS["background"], foreground=COLORS["text"],
            font=("Segoe UI", 10),
        )
        style.configure(
            "Title.TLabel", font=("Segoe UI", 22, "bold"), foreground=COLORS["text"],
        )
        style.configure(
            "Subtitle.TLabel", font=("Segoe UI", 10), foreground=COLORS["muted"],
        )
        style.configure(
            "Metric.TLabel", background=COLORS["surface"], foreground=COLORS["text"],
            font=("Segoe UI", 25, "bold"),
        )
        style.configure(
            "MetricCaption.TLabel", background=COLORS["surface"],
            foreground=COLORS["muted"], font=("Segoe UI", 9),
        )
        style.configure(
            "TButton", font=("Segoe UI", 10), padding=(12, 8),
        )
        style.configure(
            "Primary.TButton", background=COLORS["accent"], foreground="#ffffff",
            font=("Segoe UI", 10, "bold"), padding=(14, 9),
        )
        style.map(
            "Primary.TButton",
            background=[("active", "#0f578f"), ("disabled", "#9aa9b9")],
            foreground=[("disabled", "#f4f6fa")],
        )
        style.configure(
            "Treeview", background=COLORS["surface"], fieldbackground=COLORS["surface"],
            foreground=COLORS["text"], rowheight=32, font=("Segoe UI", 10),
        )
        style.configure(
            "Treeview.Heading", background="#e9eef5", foreground=COLORS["text"],
            font=("Segoe UI", 9, "bold"), padding=(8, 8),
        )
        style.map(
            "Treeview", background=[("selected", "#dcecff")],
            foreground=[("selected", COLORS["text"])],
        )

    def _build_shell(self):
        shell = ttk.Frame(self.root)
        shell.pack(fill="both", expand=True)
        shell.columnconfigure(1, weight=1)
        shell.rowconfigure(0, weight=1)

        sidebar = tk.Frame(shell, bg=COLORS["sidebar"], width=218)
        sidebar.grid(row=0, column=0, sticky="ns")
        sidebar.grid_propagate(False)
        tk.Label(
            sidebar, text="WinCare", bg=COLORS["sidebar"], fg="#ffffff",
            font=("Segoe UI", 20, "bold"), anchor="w",
        ).pack(fill="x", padx=22, pady=(28, 2))
        tk.Label(
            sidebar, text="SOFTWAREINVENTAR", bg=COLORS["sidebar"], fg="#b8c8dd",
            font=("Segoe UI", 8, "bold"), anchor="w",
        ).pack(fill="x", padx=24, pady=(0, 28))

        self.nav_buttons: dict[str, tk.Button] = {}
        for label in NAV_ITEMS:
            button = tk.Button(
                sidebar,
                text=f"  {label}",
                anchor="w",
                takefocus=True,
                relief="flat",
                borderwidth=0,
                padx=12,
                pady=10,
                bg=COLORS["sidebar"],
                fg="#e8eef7",
                activebackground=COLORS["sidebar_active"],
                activeforeground="#ffffff",
                font=("Segoe UI", 10),
                command=lambda page=label: self.show_page(page),
            )
            button.pack(fill="x", padx=10, pady=2)
            self.nav_buttons[label] = button

        tk.Label(
            sidebar, text="Nur lesen · lokal", bg=COLORS["sidebar"], fg="#b8c8dd",
            font=("Segoe UI", 9), anchor="w",
        ).pack(side="bottom", fill="x", padx=24, pady=20)

        content = ttk.Frame(shell, padding=(30, 24, 30, 14))
        content.grid(row=0, column=1, sticky="nsew")
        content.columnconfigure(0, weight=1)
        content.rowconfigure(0, weight=1)
        self.content = content

        self.status_var = tk.StringVar(
            value="Bereit. Der Scan liest Daten und ändert keine installierten Programme."
        )
        status_bar = ttk.Frame(shell, padding=(16, 8))
        status_bar.grid(row=1, column=0, columnspan=2, sticky="ew")
        ttk.Separator(status_bar).pack(fill="x", pady=(0, 8))
        ttk.Label(status_bar, textvariable=self.status_var, style="Subtitle.TLabel").pack(
            anchor="w"
        )

    def show_page(self, page: str):
        self.page = page
        for name, button in self.nav_buttons.items():
            button.configure(
                bg=COLORS["sidebar_active"] if name == page else COLORS["sidebar"]
            )
        for child in self.content.winfo_children():
            child.destroy()

        if page == "Dashboard":
            self._build_dashboard()
        elif page == "Anwendungen":
            self._build_applications()
        else:
            self._build_placeholder(page)

    def _heading(self, parent, title: str, subtitle: str):
        ttk.Label(parent, text=title, style="Title.TLabel").pack(anchor="w")
        ttk.Label(parent, text=subtitle, style="Subtitle.TLabel").pack(
            anchor="w", pady=(4, 22)
        )

    def _build_dashboard(self):
        self._heading(
            self.content, "Software im Überblick",
            "Lokale Bestandsaufnahme deiner installierten Anwendungen.",
        )

        metrics = ttk.Frame(self.content)
        metrics.pack(fill="x", pady=(0, 20))
        for column in range(3):
            metrics.columnconfigure(column, weight=1, uniform="metrics")
        self.total_metric = self._metric_card(metrics, 0, "ANWENDUNGEN")
        self.winget_metric = self._metric_card(metrics, 1, "WINGET-ZUORDNUNG")
        self.unmanaged_metric = self._metric_card(metrics, 2, "OHNE WINGET-ZUORDNUNG")
        self._update_metrics()

        panel = ttk.Frame(self.content, style="Surface.TFrame", padding=22)
        panel.pack(fill="x", pady=(0, 16))
        ttk.Label(
            panel, text="Inventar analysieren", style="TLabel",
            font=("Segoe UI", 14, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            panel,
            text="WinCare liest die WinGet-Liste und lokale Windows-Installationsdaten. "
                 "Es werden keine Updates oder Deinstallationen ausgeführt.",
            style="Subtitle.TLabel", wraplength=760, justify="left",
        ).pack(anchor="w", pady=(6, 16))
        actions = ttk.Frame(panel, style="Surface.TFrame")
        actions.pack(anchor="w")
        self.scan_button = ttk.Button(
            actions, text="Jetzt analysieren", style="Primary.TButton",
            command=self.start_scan,
        )
        self.scan_button.pack(side="left")
        ttk.Button(
            actions, text="WinGet prüfen", command=self.diagnose,
        ).pack(side="left", padx=(10, 0))
        ttk.Button(
            actions, text="Anwendungen ansehen",
            command=lambda: self.show_page("Anwendungen"),
        ).pack(side="left", padx=(10, 0))
        self.scan_progress = ttk.Progressbar(
            panel, mode="indeterminate", length=280,
        )
        self.scan_progress.pack(anchor="w", pady=(14, 0))
        self.scan_progress.pack_forget()

        quality = ttk.Frame(self.content, style="Surface.TFrame", padding=22)
        quality.pack(fill="x")
        ttk.Label(
            quality, text="Letzte Erfassung", font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w")
        self.last_scan_var = tk.StringVar(value="Noch kein Scan durchgeführt")
        ttk.Label(
            quality, textvariable=self.last_scan_var, style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(8, 0))

    def _metric_card(self, parent, column: int, caption: str):
        card = ttk.Frame(parent, style="Surface.TFrame", padding=(18, 16))
        card.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 8, 8))
        value = tk.StringVar(value="—")
        ttk.Label(card, textvariable=value, style="Metric.TLabel").pack(anchor="w")
        ttk.Label(card, text=caption, style="MetricCaption.TLabel").pack(
            anchor="w", pady=(4, 0)
        )
        return value

    def _update_metrics(self):
        total = len(self.applications)
        mapped = sum(app.source == ScanSource.WINGET for app in self.applications)
        self.total_metric.set(str(total) if self.has_scan else "—")
        self.winget_metric.set(str(mapped) if self.has_scan else "—")
        self.unmanaged_metric.set(str(total - mapped) if self.has_scan else "—")

    def _build_applications(self):
        self._heading(
            self.content, "Anwendungen",
            f"{len(self.applications)} erfasste Einträge · Suche, Filter und CSV-Export",
        )
        controls = ttk.Frame(self.content)
        controls.pack(fill="x", pady=(0, 12))

        self.search_var = tk.StringVar()
        ttk.Label(controls, text="Suchen:").pack(side="left", padx=(0, 6))
        search = ttk.Entry(controls, textvariable=self.search_var)
        search.configure(takefocus=True)
        search.pack(side="left", fill="x", expand=True)
        search.bind("<KeyRelease>", lambda _event: self.refresh_table())
        search.bind("<Return>", lambda _event: self.refresh_table())

        self.source_var = tk.StringVar(value="Alle Quellen")
        ttk.Label(controls, text="Quelle:").pack(side="left", padx=(10, 6))
        source_filter = ttk.Combobox(
            controls, textvariable=self.source_var, state="readonly", width=27,
            values=("Alle Quellen", "WinGet", "Registry", "Keine WinGet-Zuordnung"),
        )
        source_filter.pack(side="left", padx=(10, 0))
        source_filter.bind("<<ComboboxSelected>>", lambda _event: self.refresh_table())

        ttk.Button(
            controls, text="CSV exportieren", command=self.export_csv,
        ).pack(side="left", padx=(10, 0))

        table_frame = ttk.Frame(self.content)
        table_frame.pack(fill="both", expand=True)
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)
        columns = ("name", "publisher", "version", "available", "source", "match")
        self.table = ttk.Treeview(
            table_frame, columns=columns, show="headings", selectmode="browse",
            takefocus=True,
        )
        headings = {
            "name": ("Name", 280),
            "publisher": ("Hersteller", 200),
            "version": ("Installierte Version", 150),
            "available": ("Verfügbare Version", 150),
            "source": ("Quelle", 150),
            "match": ("Zuordnung", 210),
        }
        for column, (label, width) in headings.items():
            self.table.heading(
                column, text=label,
                command=lambda key=column: self.sort_by(key),
            )
            self.table.column(column, width=width, minwidth=100, anchor="w")
        self.table.grid(row=0, column=0, sticky="nsew")
        vertical = ttk.Scrollbar(
            table_frame, orient="vertical", command=self.table.yview,
        )
        vertical.grid(row=0, column=1, sticky="ns")
        self.table.configure(yscrollcommand=vertical.set)
        self.table.bind("<<TreeviewSelect>>", self.show_details)
        self.table.bind("<Return>", self.show_details)

        self.details_var = tk.StringVar(value="Wähle einen Eintrag, um alle Details zu sehen.")
        details = ttk.Label(
            self.content, textvariable=self.details_var, style="Subtitle.TLabel",
            wraplength=850, justify="left",
        )
        details.pack(fill="x", pady=(12, 0))
        self.refresh_table()

    def _build_placeholder(self, page: str):
        self._heading(self.content, page, "Dieser Bereich ist in dieser Version noch nicht verfügbar.")
        notice = ttk.Frame(self.content, style="Surface.TFrame", padding=22)
        notice.pack(fill="x")
        ttk.Label(
            notice,
            text="Updates und Deinstallationen bleiben deaktiviert. "
                 "WinCare führt beim Scan keine Änderungen am System aus.",
            wraplength=760, justify="left",
        ).pack(anchor="w")

    def start_scan(self):
        if self.scan_thread is not None and self.scan_thread.is_alive():
            return
        self.scan_button.configure(state="disabled")
        self.scan_progress.pack(anchor="w", pady=(14, 0))
        self.scan_progress.start(12)
        self.status_var.set("Inventar wird gelesen. Die Oberfläche bleibt bedienbar.")

        def scan():
            try:
                result, applications = scan_inventory()
            except (OSError, RuntimeError, ValueError) as exc:
                self.events.put(("error", f"Inventarscan fehlgeschlagen: {exc}"))
            else:
                self.events.put(("success", result, applications))

        self.scan_thread = threading.Thread(target=scan, name="wincare-scan", daemon=True)
        self.scan_thread.start()

    def _poll_events(self):
        try:
            while True:
                event = self.events.get_nowait()
                if event[0] == "error":
                    self._scan_failed(event[1])
                elif event[0] == "diagnose":
                    result = event[1]
                    state = "bereit" if result.exit_code == 0 else "nicht bereit"
                    self.status_var.set(f"WinGet: {state}")
                    messagebox.showinfo(
                        "WinGet-Diagnose",
                        f"WinGet: {state}\n{result.output or result.error}",
                        parent=self.root,
                    )
                else:
                    self._scan_finished(event[1], event[2])
        except queue.Empty:
            pass
        self.root.after(100, self._poll_events)

    def _scan_failed(self, message: str):
        self._stop_progress()
        self.status_var.set(message)
        messagebox.showerror("Scan fehlgeschlagen", message, parent=self.root)

    def _scan_finished(self, result: CommandResult, applications: list[InstalledApplication]):
        self._stop_progress()
        self.applications = applications
        self.has_scan = True
        try:
            captured = save_snapshot(applications)
        except (OSError, sqlite3.Error) as exc:
            self.last_scan_var.set(f"Erfasst, aber lokal nicht gespeichert: {exc}")
        else:
            self.last_scan_var.set(f"Erfassungszeit (UTC): {captured}")

        self._update_metrics()
        if result.exit_code == 0:
            self.status_var.set(f"Scan abgeschlossen: {len(applications)} Anwendungen erfasst.")
        else:
            detail = result.error or "WinGet konnte das Inventar nicht vollständig lesen."
            self.status_var.set(
                f"Teilscan: {len(applications)} Einträge. {detail}"
            )
        self.show_page("Anwendungen")

    def _stop_progress(self):
        if self.scan_button.winfo_exists():
            self.scan_button.configure(state="normal")
        if self.scan_progress.winfo_exists():
            self.scan_progress.stop()
            self.scan_progress.pack_forget()

    def sort_by(self, column: str):
        self.sort_reverse = not self.sort_reverse if self.sort_column == column else False
        self.sort_column = column
        self.refresh_table()

    def visible_applications(self) -> list[InstalledApplication]:
        query = self.search_var.get() if hasattr(self, "search_var") else ""
        source = self.source_var.get() if hasattr(self, "source_var") else "Alle Quellen"
        apps = filter_applications(self.applications, query, source)
        sort_keys = {
            "name": lambda app: app.display_name.casefold(),
            "publisher": lambda app: (app.publisher or "").casefold(),
            "version": lambda app: (app.installed_version or "").casefold(),
            "available": lambda app: (app.available_version or "").casefold(),
            "source": lambda app: app.source.value,
            "match": lambda app: app.uncertainty.casefold(),
        }
        return sorted(
            apps, key=sort_keys[self.sort_column], reverse=self.sort_reverse,
        )

    def refresh_table(self):
        if not hasattr(self, "table"):
            return
        for item in self.table.get_children():
            self.table.delete(item)
        for index, app in enumerate(self.visible_applications()):
            source = (
                "WinGet" if app.source == ScanSource.WINGET else
                "Registry" if app.source == ScanSource.REGISTRY else
                "Unbekannt"
            )
            match = "WinGet-Zuordnung" if app.source == ScanSource.WINGET else "Keine Zuordnung"
            self.table.insert(
                "", "end", iid=str(index),
                values=(
                    app.display_name, app.publisher or "unbekannt",
                    app.installed_version or "unbekannt",
                    app.available_version or "unbekannt", source, match,
                ),
            )
        count = len(self.visible_applications())
        self.status_var.set(f"{count} Einträge in der aktuellen Ansicht.")

    def show_details(self, _event=None):
        selected = self.table.selection()
        if not selected:
            return
        index = int(selected[0])
        apps = self.visible_applications()
        if index >= len(apps):
            return
        app = apps[index]
        observations = ", ".join(item.source.value for item in app.observations) or "unbekannt"
        self.details_var.set(
            f"{app.display_name}  |  Hersteller: {app.publisher or 'unbekannt'}  |  "
            f"Version: {app.installed_version or 'unbekannt'}  |  "
            f"Paket-ID: {app.package_id or 'unbekannt'}\n"
            f"Quelle: {app.source.value}  |  Beobachtet über: {observations}  |  "
            f"Status: {app.uncertainty}"
        )

    def export_csv(self):
        apps = self.visible_applications()
        if not apps:
            self.status_var.set("Keine passenden Anwendungen zum Exportieren.")
            return
        path = filedialog.asksaveasfilename(
            parent=self.root, title="Inventar als CSV speichern",
            initialfile="wincare-inventar.csv",
            defaultextension=".csv",
            filetypes=(("CSV-Dateien", "*.csv"),),
        )
        if not path:
            return
        try:
            Path(path).write_text(
                applications_to_csv(apps), encoding="utf-8-sig", newline="",
            )
        except OSError as exc:
            messagebox.showerror("CSV-Export fehlgeschlagen", str(exc), parent=self.root)
            return
        self.status_var.set(f"{len(apps)} Einträge exportiert.")

    def diagnose(self):
        if self.diagnose_thread is not None and self.diagnose_thread.is_alive():
            return
        self.status_var.set("WinGet-Verfügbarkeit wird geprüft...")

        def check():
            self.events.put(("diagnose", check_winget()))

        self.diagnose_thread = threading.Thread(
            target=check, name="wincare-diagnose", daemon=True,
        )
        self.diagnose_thread.start()

    def run(self):
        self.root.mainloop()


def main():
    MainWindow().run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
