import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from google import genai
from google.genai import types
from PyQt6.QtCore import QDate, Qt, QThread, QTime, pyqtSignal
from PyQt6.QtGui import QAction, QClipboard, QFont, QIcon
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDateEdit, QDialog,
    QDoubleSpinBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QMainWindow, QMessageBox, QPushButton, QSpinBox,
    QStatusBar, QTextEdit, QTimeEdit, QVBoxLayout, QWidget
)
from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

try:
    from timezonefinder import TimezoneFinder
    from zoneinfo import ZoneInfo
    _HAS_TZ = True
    _TZ_FINDER = TimezoneFinder()
except Exception:
    _HAS_TZ = False

from calculator import calculate_chart, get_sign_and_degree, PLANET_NAMES, PLANET_NAMES_ES
from chart_widget import ChartWidget

PROGRAM_NAME = 'Astro Plotter'
PROGRAM_VERSION = '1.1.1'
PROGRAM_DESCRIPTION = 'Generador de Carta Astral\ncon prompt e interpretación IA\n\nProgram by edfasano70'


class GeminiWorker(QThread):
    finished_ok = pyqtSignal(str)
    finished_err = pyqtSignal(str)

    def __init__(self, api_key, model_name, prompt, parent=None):
        super().__init__(parent)
        self.api_key = api_key
        self.model_name = model_name
        self.prompt = prompt

    def run(self):
        try:
            client = genai.Client(api_key=self.api_key)
            try:
                config = types.GenerateContentConfig(
                    automatic_function_calling=types.AutomaticFunctionCallingConfig(
                        disable=True
                    )
                )
                response = client.models.generate_content(
                    model=self.model_name,
                    contents=self.prompt,
                    config=config,
                )
                text = (response.text or "").strip()
                if not text:
                    self.finished_err.emit("La API devolvió una respuesta vacía.")
                    return
                self.finished_ok.emit(text)
            finally:
                client.close()
        except Exception as e:
            self.finished_err.emit(str(e))


class MapDialog(QDialog):
    def __init__(self, lat, lon, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Seleccionar ubicación en el mapa")
        self.setGeometry(100, 100, 900, 600)
        self.result_lat = float(lat)
        self.result_lon = float(lon)

        layout = QVBoxLayout(self)
        self.web_view = QWebEngineView()
        layout.addWidget(self.web_view)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        accept_btn = QPushButton("Usar esta ubicación")
        accept_btn.clicked.connect(self.accept_location)
        btn_layout.addWidget(accept_btn)
        layout.addLayout(btn_layout)

        self.load_map()

    def load_map(self):
        import folium

        m = folium.Map(
            location=[self.result_lat, self.result_lon],
            zoom_start=10,
            control_scale=True
        )
        folium.Marker(
            [self.result_lat, self.result_lon],
            draggable=True,
            popup="Ubicación de nacimiento"
        ).add_to(m)

        html = m.get_root().render()
        js_script = """
        <script>
        window._astroMarker = null;
        document.addEventListener('DOMContentLoaded', function() {
            setTimeout(function() {
                var map = null;
                for (var key in window) {
                    try {
                        if (window[key] instanceof L.Map) {
                            map = window[key];
                            break;
                        }
                    } catch (e) {}
                }
                if (!map) return;

                map.eachLayer(function(layer) {
                    if (layer instanceof L.Marker) {
                        window._astroMarker = layer;
                    }
                });

                if (window._astroMarker) {
                    window._astroMarker.on('dragend', function(e) {
                        var pos = e.target.getLatLng();
                        map.panTo(pos);
                    });
                }

                map.on('click', function(e) {
                    if (window._astroMarker) {
                        window._astroMarker.setLatLng(e.latlng);
                        map.panTo(e.latlng);
                    }
                });
            }, 500);
        });

        function getAstroCoords() {
            if (window._astroMarker) {
                var pos = window._astroMarker.getLatLng();
                return pos.lat + ';' + pos.lng;
            }
            for (var key in window) {
                try {
                    if (window[key] instanceof L.Map) {
                        var c = window[key].getCenter();
                        return c.lat + ';' + c.lng;
                    }
                } catch (e) {}
            }
            return null;
        }
        </script>
        """
        html = html.replace('</body>', js_script + '</body>')
        self.web_view.setHtml(html)

    def accept_location(self):
        self.web_view.page().runJavaScript("getAstroCoords();", self._on_coords_ready)

    def _on_coords_ready(self, result):
        if result and ';' in str(result):
            parts = str(result).split(';')
            try:
                self.result_lat = float(parts[0])
                self.result_lon = float(parts[1])
            except (ValueError, IndexError):
                pass
        self.accept()


class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Acerca de")
        self.setFixedSize(300, 330)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(6)

        icon_path = Path(__file__).parent / "icon.png"
        if icon_path.exists():
            splash_label = QLabel(self)
            splash_label.setPixmap(QIcon(str(icon_path)).pixmap(128, 128))
            splash_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(splash_label)

        title_label = QLabel(PROGRAM_NAME, self)
        title_label.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title_label)

        version_label = QLabel(f"Versión {PROGRAM_VERSION}", self)
        version_label.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        version_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(version_label)

        desc_label = QLabel(PROGRAM_DESCRIPTION, self)
        desc_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(desc_label)

        layout.addStretch()

        btn_close = QPushButton("Cerrar", self)
        btn_close.clicked.connect(self.accept)
        layout.addWidget(btn_close)


class AstralChartApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(PROGRAM_NAME)
        self.setGeometry(100, 100, 1320, 800)
        icon_path = Path(__file__).parent / "icon.png"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        self.dark_mode = True
        self.state_file = Path.home() / ".astral_chart_state.json"
        self.last_chart_data = None
        self.gemini_worker = None

        self.setup_ui()
        self.load_state()
        if not self.api_key_input.text().strip():
            env_key = os.environ.get("GEMINI_API_KEY", "").strip()
            if env_key:
                self.api_key_input.setText(env_key)
        self.sync_utc_auto_state()
        self.apply_theme()

    def setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)

        # Panel izquierdo: datos y prompt
        form_panel = QWidget()
        form_layout = QVBoxLayout(form_panel)
        form_panel.setFixedWidth(320)

        title = QLabel("Datos de Nacimiento")
        title.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        form_layout.addWidget(title)

        form = QFormLayout()

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Nombre completo")
        form.addRow("Nombre:", self.name_input)

        self.date_input = QDateEdit()
        self.date_input.setCalendarPopup(True)
        self.date_input.setDate(QDate.currentDate())
        self.date_input.setDisplayFormat("dd/MM/yyyy")
        self.date_input.dateChanged.connect(self.on_datetime_or_coords_changed)
        form.addRow("Fecha:", self.date_input)

        self.time_input = QTimeEdit()
        self.time_input.setTime(QTime.currentTime())
        self.time_input.setDisplayFormat("HH:mm")
        self.time_input.timeChanged.connect(self.on_datetime_or_coords_changed)
        form.addRow("Hora:", self.time_input)

        self.utc_offset = QSpinBox()
        self.utc_offset.setRange(-12, 14)
        self.utc_offset.setValue(0)
        self.utc_offset.setSuffix(" h")

        self.utc_auto_checkbox = QCheckBox("Auto")
        self.utc_auto_checkbox.setChecked(True)
        self.utc_auto_checkbox.toggled.connect(self.sync_utc_auto_state)

        utc_widget = QWidget()
        utc_layout = QHBoxLayout(utc_widget)
        utc_layout.setContentsMargins(0, 0, 0, 0)
        utc_layout.addWidget(self.utc_offset)
        utc_layout.addWidget(self.utc_auto_checkbox)
        form.addRow("UTC Offset:", utc_widget)

        self.lat_input = QDoubleSpinBox()
        self.lat_input.setRange(-90, 90)
        self.lat_input.setValue(40.4168)
        self.lat_input.setDecimals(4)
        self.lat_input.valueChanged.connect(self.on_datetime_or_coords_changed)
        form.addRow("Latitud:", self.lat_input)

        self.lon_input = QDoubleSpinBox()
        self.lon_input.setRange(-180, 180)
        self.lon_input.setValue(-3.7038)
        self.lon_input.setDecimals(4)
        self.lon_input.valueChanged.connect(self.on_datetime_or_coords_changed)
        form.addRow("Longitud:", self.lon_input)

        map_btn = QPushButton("Seleccionar en mapa")
        map_btn.clicked.connect(self.open_map)
        form.addRow("", map_btn)

        self.api_key_input = QLineEdit()
        self.api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_input.setPlaceholderText("Pega tu Gemini API Key")

        self.toggle_key_btn = QPushButton("Ver")
        self.toggle_key_btn.setFixedWidth(48)
        self.toggle_key_btn.clicked.connect(self.toggle_api_key_visibility)

        key_row = QWidget()
        key_layout = QHBoxLayout(key_row)
        key_layout.setContentsMargins(0, 0, 0, 0)
        key_layout.addWidget(self.api_key_input)
        key_layout.addWidget(self.toggle_key_btn)
        form.addRow("Gemini Key:", key_row)

        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        self.model_combo.addItems([
            "gemini-4-carbon",
            "gemini-4-neon",
            "gemini-3.8-flash",
            "gemini-3.1-flash-lite",
        ])
        form.addRow("Modelo IA:", self.model_combo)

        form_layout.addLayout(form)

        generate_btn = QPushButton("Generar Carta Astral")
        generate_btn.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        generate_btn.clicked.connect(self.generate_chart)
        form_layout.addWidget(generate_btn)

        self.ai_btn = QPushButton("Obtener Interpretación IA")
        self.ai_btn.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        self.ai_btn.clicked.connect(self.request_ai_interpretation)
        form_layout.addWidget(self.ai_btn)

        pdf_btn = QPushButton("Generar PDF")
        pdf_btn.setFont(QFont("Arial", 10))
        pdf_btn.clicked.connect(self.generate_pdf)
        form_layout.addWidget(pdf_btn)

        self.info_text = QTextEdit()
        self.info_text.setReadOnly(True)
        self.info_text.setFont(QFont("Courier", 9))
        self.info_text.setMaximumHeight(165)
        form_layout.addWidget(self.info_text)

        interp_title = QLabel("Prompt para IA")
        interp_title.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        form_layout.addWidget(interp_title)

        self.interpretation_text = QTextEdit()
        self.interpretation_text.setReadOnly(True)
        self.interpretation_text.setFont(QFont("Courier", 9))
        self.interpretation_text.setMaximumHeight(120)
        form_layout.addWidget(self.interpretation_text)

        copy_btn = QPushButton("Copiar prompt")
        copy_btn.clicked.connect(self.copy_prompt)
        form_layout.addWidget(copy_btn)

        main_layout.addWidget(form_panel)

        # Centro: rueda de la carta astral
        self.chart_widget = ChartWidget()
        main_layout.addWidget(self.chart_widget, stretch=1)

        # Panel derecho: interpretación generada por Gemini
        result_panel = QWidget()
        result_layout = QVBoxLayout(result_panel)
        result_panel.setFixedWidth(400)

        ai_title = QLabel("Interpretación de la Carta (Gemini)")
        ai_title.setFont(QFont("Arial", 13, QFont.Weight.Bold))
        result_layout.addWidget(ai_title)

        self.ai_output_text = QTextEdit()
        self.ai_output_text.setReadOnly(True)
        self.ai_output_text.setFont(QFont("Arial", 10))
        self.ai_output_text.setPlaceholderText(
            "Ingresa tu API Key de Gemini AI Studio, genera la carta y haz clic en "
            "\"Obtener Interpretación IA\"..."
        )
        result_layout.addWidget(self.ai_output_text)

        copy_ai_btn = QPushButton("Copiar interpretación")
        copy_ai_btn.clicked.connect(self.copy_ai_interpretation)
        result_layout.addWidget(copy_ai_btn)

        main_layout.addWidget(result_panel)

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Listo")

        menubar = self.menuBar()

        file_menu = menubar.addMenu("Archivo")
        clear_action = QAction("Limpiar estado", self)
        clear_action.triggered.connect(self.clear_state)
        file_menu.addAction(clear_action)
        file_menu.addSeparator()
        exit_action = QAction("Salir", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        view_menu = menubar.addMenu("Vista")
        theme_action = QAction("Modo oscuro/claro", self)
        theme_action.triggered.connect(self.toggle_theme)
        view_menu.addAction(theme_action)

        help_menu = menubar.addMenu("Ayuda")
        about_action = QAction("Acerca de...", self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

    def toggle_api_key_visibility(self):
        if self.api_key_input.echoMode() == QLineEdit.EchoMode.Password:
            self.api_key_input.setEchoMode(QLineEdit.EchoMode.Normal)
            self.toggle_key_btn.setText("Ocultar")
        else:
            self.api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
            self.toggle_key_btn.setText("Ver")

    def request_ai_interpretation(self):
        if self.gemini_worker and self.gemini_worker.isRunning():
            QMessageBox.information(self, "En curso", "Ya se está generando una interpretación.")
            return

        api_key = self.api_key_input.text().strip()
        if not api_key:
            QMessageBox.warning(
                self,
                "Falta API Key",
                "Por favor ingresa tu API Key de Google Gemini AI Studio."
            )
            return

        prompt = self.interpretation_text.toPlainText().strip()
        if not prompt:
            self.generate_chart()
            prompt = self.interpretation_text.toPlainText().strip()
            if not prompt:
                return

        model_name = self.model_combo.currentText().strip() or "gemini-4-carbon"
        self.ai_btn.setEnabled(False)
        self.ai_output_text.setPlainText("Consultando a Gemini...")
        self.status_bar.showMessage(f"Generando interpretación con {model_name}...")

        self.gemini_worker = GeminiWorker(api_key, model_name, prompt, self)
        self.gemini_worker.finished_ok.connect(self._on_ai_success)
        self.gemini_worker.finished_err.connect(self._on_ai_error)
        self.gemini_worker.finished.connect(lambda: self.ai_btn.setEnabled(True))
        self.gemini_worker.start()

    def _on_ai_success(self, text):
        self.ai_output_text.setPlainText(text)
        self.save_state()
        self.status_bar.showMessage("Interpretación IA generada", 4000)

    def _on_ai_error(self, err_msg):
        self.ai_output_text.setPlainText("")
        self.status_bar.showMessage("Error al consultar Gemini", 4000)
        QMessageBox.critical(self, "Error de Gemini API", f"No se pudo obtener la interpretación:\n{err_msg}")

    def copy_ai_interpretation(self):
        text = self.ai_output_text.toPlainText().strip()
        if not text:
            QMessageBox.information(self, "Sin interpretación", "Aún no hay una interpretación generada.")
            return
        QApplication.clipboard().setText(text, QClipboard.Mode.Clipboard)
        QMessageBox.information(self, "Copiado", "Interpretación copiada al portapapeles.")

    def show_about(self):
        AboutDialog(self).exec()

    def _set_inputs_blocked(self, blocked):
        for widget in (
            self.date_input, self.time_input, self.utc_offset,
            self.utc_auto_checkbox, self.lat_input, self.lon_input
        ):
            widget.blockSignals(blocked)

    def load_state(self):
        try:
            if not self.state_file.exists():
                return
            with open(self.state_file, "r", encoding="utf-8") as f:
                state = json.load(f)

            geo = state.get("geometry", {})
            if geo:
                self.setGeometry(
                    geo.get("x", 100), geo.get("y", 100),
                    geo.get("w", 1320), geo.get("h", 800)
                )

            self.dark_mode = bool(state.get("dark_mode", True))
            data = state.get("form_data", {})
            if data:
                self._set_inputs_blocked(True)
                try:
                    if "name" in data:
                        self.name_input.setText(str(data["name"]))
                    if "date" in data:
                        d = QDate.fromString(data["date"], "dd/MM/yyyy")
                        if d.isValid():
                            self.date_input.setDate(d)
                    if "time" in data:
                        t = QTime.fromString(data["time"], "HH:mm")
                        if t.isValid():
                            self.time_input.setTime(t)
                    if "utc_auto" in data:
                        self.utc_auto_checkbox.setChecked(bool(data["utc_auto"]))
                    if "utc_offset" in data:
                        self.utc_offset.setValue(int(data["utc_offset"]))
                    if "lat" in data:
                        self.lat_input.setValue(float(data["lat"]))
                    if "lon" in data:
                        self.lon_input.setValue(float(data["lon"]))
                    if "api_key" in data and data["api_key"]:
                        self.api_key_input.setText(str(data["api_key"]))
                    if "model" in data and data["model"]:
                        self.model_combo.setCurrentText(str(data["model"]))
                finally:
                    self._set_inputs_blocked(False)

                if self.utc_auto_checkbox.isChecked():
                    self.update_utc_offset_from_coords()
        except Exception:
            pass

    def apply_theme(self):
        if self.dark_mode:
            self.setStyleSheet("""
                QMainWindow, QWidget {
                    background-color: #1e1e2e;
                    color: #ffffff;
                }
                QLineEdit, QDateEdit, QTimeEdit, QDoubleSpinBox, QSpinBox, QTextEdit, QComboBox {
                    background-color: #2d2d44;
                    color: #ffffff;
                    border: 1px solid #444466;
                    padding: 4px;
                    border-radius: 4px;
                }
                QLineEdit:disabled, QDateEdit:disabled, QTimeEdit:disabled,
                QDoubleSpinBox:disabled, QSpinBox:disabled {
                    background-color: #252538;
                    color: #9a9ab0;
                }
                QPushButton {
                    background-color: #16213e;
                    color: #ffffff;
                    border: 1px solid #0f3460;
                    padding: 6px;
                    border-radius: 4px;
                }
                QPushButton:hover {
                    background-color: #0f3460;
                }
                QPushButton:disabled {
                    background-color: #1b1b2b;
                    color: #777799;
                }
                QLabel, QCheckBox {
                    color: #ffffff;
                }
                QStatusBar {
                    background-color: #252535;
                    color: #ffffff;
                }
            """)
            self.chart_widget.set_dark_mode(True)
        else:
            self.setStyleSheet("""
                QMainWindow, QWidget {
                    background-color: #f0f0f0;
                    color: #1a1a1a;
                }
                QLineEdit, QDateEdit, QTimeEdit, QDoubleSpinBox, QSpinBox, QTextEdit, QComboBox {
                    background-color: #ffffff;
                    color: #1a1a1a;
                    border: 1px solid #cccccc;
                    padding: 4px;
                    border-radius: 4px;
                }
                QLineEdit:disabled, QDateEdit:disabled, QTimeEdit:disabled,
                QDoubleSpinBox:disabled, QSpinBox:disabled {
                    background-color: #e6e6e6;
                    color: #777777;
                }
                QPushButton {
                    background-color: #e0e0e0;
                    color: #1a1a1a;
                    border: 1px solid #bbbbbb;
                    padding: 6px;
                    border-radius: 4px;
                }
                QPushButton:hover {
                    background-color: #d0d0d0;
                }
                QLabel, QCheckBox {
                    color: #1a1a1a;
                }
                QStatusBar {
                    background-color: #e0e0e0;
                    color: #1a1a1a;
                }
            """)
            self.chart_widget.set_dark_mode(False)

    def toggle_theme(self):
        self.dark_mode = not self.dark_mode
        self.apply_theme()
        self.save_state()

    def save_state(self):
        try:
            geo = self.geometry()
            state = {
                "geometry": {
                    "x": geo.x(),
                    "y": geo.y(),
                    "w": geo.width(),
                    "h": geo.height()
                },
                "dark_mode": self.dark_mode,
                "form_data": {
                    "name": self.name_input.text(),
                    "date": self.date_input.date().toString("dd/MM/yyyy"),
                    "time": self.time_input.time().toString("HH:mm"),
                    "utc_auto": self.utc_auto_checkbox.isChecked(),
                    "utc_offset": self.utc_offset.value(),
                    "lat": self.lat_input.value(),
                    "lon": self.lon_input.value(),
                    "api_key": self.api_key_input.text().strip(),
                    "model": self.model_combo.currentText().strip()
                }
            }
            with open(self.state_file, "w", encoding="utf-8") as f:
                json.dump(state, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def clear_state(self):
        if self.state_file.exists():
            self.state_file.unlink()
        self._set_inputs_blocked(True)
        try:
            self.name_input.clear()
            self.date_input.setDate(QDate.currentDate())
            self.time_input.setTime(QTime.currentTime())
            self.utc_auto_checkbox.setChecked(True)
            self.utc_offset.setValue(0)
            self.lat_input.setValue(40.4168)
            self.lon_input.setValue(-3.7038)
        finally:
            self._set_inputs_blocked(False)

        self.info_text.clear()
        self.interpretation_text.clear()
        self.ai_output_text.clear()
        self.last_chart_data = None
        self.sync_utc_auto_state()
        self.status_bar.showMessage("Estado limpiado", 3000)

    def closeEvent(self, event):
        self.save_state()
        super().closeEvent(event)

    def sync_utc_auto_state(self):
        auto_enabled = self.utc_auto_checkbox.isChecked()
        self.utc_offset.setEnabled(not auto_enabled)
        if auto_enabled:
            self.update_utc_offset_from_coords()

    def on_datetime_or_coords_changed(self):
        if self.utc_auto_checkbox.isChecked():
            self.update_utc_offset_from_coords()

    def update_utc_offset_from_coords(self):
        lat = self.lat_input.value()
        lon = self.lon_input.value()
        dt = datetime(
            self.date_input.date().year(),
            self.date_input.date().month(),
            self.date_input.date().day(),
            self.time_input.time().hour(),
            self.time_input.time().minute()
        )
        offset = self.calculate_utc_offset(lat, lon, dt)
        if offset is not None:
            self.utc_offset.setValue(int(round(offset)))

    def calculate_utc_offset(self, lat, lon, dt):
        if not _HAS_TZ:
            return None
        try:
            tz_name = _TZ_FINDER.timezone_at(lat=lat, lng=lon)
            if not tz_name:
                return None
            dt_aware = dt.replace(tzinfo=ZoneInfo(tz_name))
            offset = dt_aware.utcoffset()
            if offset is None:
                return None
            return offset.total_seconds() / 3600.0
        except Exception:
            return None

    def open_map(self):
        lat = self.lat_input.value()
        lon = self.lon_input.value()
        dlg = MapDialog(lat, lon, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._set_inputs_blocked(True)
            try:
                self.lat_input.setValue(dlg.result_lat)
                self.lon_input.setValue(dlg.result_lon)
            finally:
                self._set_inputs_blocked(False)
            if self.utc_auto_checkbox.isChecked():
                self.update_utc_offset_from_coords()

    def build_prompt(self, name, date, time, utc_offset, lat, lon, planets, ascendant, houses):
        asc_sign, asc_symbol, asc_deg = get_sign_and_degree(ascendant)

        lines = [
            "Eres un astrólogo profesional con amplia experiencia en astrología psicológica y predictiva. "
            "Realiza una interpretación completa y detallada de la siguiente carta astral.",
            "",
            "INSTRUCCIONES:",
            "1. Estructura la interpretación en secciones claras: Ascendente, Sol, Luna, Mercurio, Venus, Marte, Júpiter, Saturno, Casas y Aspectos principales.",
            "2. Explica la interacción entre los planetas y su influencia en la personalidad.",
            "3. Incluye puntos fuertes, desafíos y recomendaciones prácticas.",
            "4. Usa un lenguaje claro pero profundo, evitando jerga innecesaria.",
            "5. Sé respetuoso y constructivo en la interpretación.",
            "",
            "--- DATOS DE LA CARTA ASTRAL ---",
            f"Nombre: {name}",
            f"Fecha de nacimiento: {date.toString('dd/MM/yyyy')}",
            f"Hora de nacimiento: {time.toString('HH:mm')} (UTC{utc_offset:+d})",
            f"Latitud: {lat:.4f}°",
            f"Longitud: {lon:.4f}°",
            "",
            "--- ASCENDENTE ---",
            f"{asc_symbol} {asc_sign} a {asc_deg:.2f}°",
            "",
            "--- POSICIONES PLANETARIAS ---"
        ]

        for p in PLANET_NAMES:
            sign, symbol, deg = get_sign_and_degree(planets[p])
            lines.append(f"• {PLANET_NAMES_ES[p]} ({symbol}): {sign} a {deg:.2f}°")

        lines.append("\n--- CASAS (sistema igual) ---")
        for i, h in enumerate(houses):
            sign, symbol, deg = get_sign_and_degree(h)
            lines.append(f"• Casa {i + 1}: {symbol} {sign} a {deg:.2f}°")

        lines.append("\n--- ASPECTOS PRINCIPALES ---")
        lines.append(self.get_aspects_text(planets).rstrip())
        lines.append("--- FIN DE LA CARTA ASTRAL ---")
        lines.append("\nPor favor, proporciona una interpretación completa basándote en estos datos.")
        return "\n".join(lines)

    def get_aspects_text(self, planets):
        aspects_text = ""
        orb = 8.0
        aspect_types = [
            (0, "Conjunción"),
            (60, "Sextil"),
            (90, "Cuadratura"),
            (120, "Trígono"),
            (180, "Oposición")
        ]
        names = list(planets.keys())
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                diff = abs(planets[names[i]] - planets[names[j]])
                if diff > 180:
                    diff = 360 - diff
                for angle, aspect_name in aspect_types:
                    if abs(diff - angle) <= orb:
                        aspects_text += (
                            f"• {PLANET_NAMES_ES[names[i]]} - {PLANET_NAMES_ES[names[j]]}: "
                            f"{aspect_name} ({angle}°)\n"
                        )
                        break
        return aspects_text if aspects_text else "No hay aspectos principales dentro del orbe de 8°.\n"

    def copy_prompt(self):
        prompt = self.interpretation_text.toPlainText().strip()
        if not prompt:
            QMessageBox.information(self, "Sin prompt", "Primero genera una carta astral.")
            return
        QApplication.clipboard().setText(prompt, QClipboard.Mode.Clipboard)
        QMessageBox.information(self, "Copiado", "Prompt copiado al portapapeles.")

    def generate_chart(self):
        name = self.name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Advertencia", "Por favor ingresa un nombre.")
            return

        if self.utc_auto_checkbox.isChecked():
            self.update_utc_offset_from_coords()

        date = self.date_input.date()
        time = self.time_input.time()
        utc_offset = self.utc_offset.value()
        lat = self.lat_input.value()
        lon = self.lon_input.value()

        try:
            planets, ascendant, houses = calculate_chart(
                date.year(), date.month(), date.day(),
                time.hour(), time.minute(),
                utc_offset, lat, lon
            )
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo calcular la carta astral:\n{str(e)}")
            return

        asc_sign, asc_symbol, asc_deg = get_sign_and_degree(ascendant)

        info = f"<h2>Carta Astral de {name}</h2>"
        info += f"<b>Fecha:</b> {date.toString('dd/MM/yyyy')}<br>"
        info += f"<b>Hora:</b> {time.toString('HH:mm')} (UTC{utc_offset:+d})<br>"
        info += f"<b>Latitud:</b> {lat:.4f}°<br>"
        info += f"<b>Longitud:</b> {lon:.4f}°<br><br>"

        info += "<b>Ascendente:</b><br>"
        info += f"  {asc_symbol} {asc_sign} {asc_deg:.2f}°<br><br>"

        info += "<b>Planetas:</b><br>"
        for p in PLANET_NAMES:
            sign, symbol, deg = get_sign_and_degree(planets[p])
            info += f"  {symbol} {PLANET_NAMES_ES[p]}: {sign} {deg:.2f}°<br>"

        info += "<br><b>Casas (sistema igual):</b><br>"
        for i, h in enumerate(houses):
            sign, symbol, deg = get_sign_and_degree(h)
            info += f"  Casa {i + 1}: {symbol} {sign} {deg:.2f}°<br>"

        self.info_text.setHtml(info)

        date_label = f"{date.toString('dd/MM/yyyy')} (UTC{utc_offset:+d})"
        time_label = time.toString("HH:mm")
        place_label = f"Lat: {lat:.4f}°, Lon: {lon:.4f}°"

        self.chart_widget.set_data(
            planets, ascendant, houses,
            person_name=name,
            person_date=date_label,
            person_time=time_label,
            person_place=place_label
        )

        self.last_chart_data = {
            "name": name,
            "date_label": date_label,
            "time_label": time_label,
            "place_label": place_label,
            "ascendant": (asc_sign, asc_deg),
            "planets": {
                p: (get_sign_and_degree(planets[p])[0], get_sign_and_degree(planets[p])[2])
                for p in PLANET_NAMES
            },
            "houses": [
                (get_sign_and_degree(h)[0], get_sign_and_degree(h)[2]) for h in houses
            ]
        }

        prompt = self.build_prompt(name, date, time, utc_offset, lat, lon, planets, ascendant, houses)
        self.interpretation_text.setPlainText(prompt)

        self.save_state()
        self.status_bar.showMessage("Carta astral generada correctamente", 3000)

    def _draw_wrapped_lines(self, c, lines, x, y, line_height, bottom_margin, page_size):
        _width, height = page_size
        for line in lines:
            if y < bottom_margin:
                c.showPage()
                c.setFont("Helvetica", 10)
                y = height - 50
            c.drawString(x, y, line)
            y -= line_height
        return y

    def generate_pdf(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Guardar PDF", "", "Archivos PDF (*.pdf)"
        )
        if not file_path:
            return

        if not file_path.lower().endswith(".pdf"):
            file_path += ".pdf"

        tmp_file = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        img_path = tmp_file.name
        tmp_file.close()

        prev_dark = self.chart_widget.dark_mode

        try:
            if prev_dark:
                self.chart_widget.set_dark_mode(False)
                self.chart_widget.repaint()
                QApplication.processEvents()

            pixmap = self.chart_widget.grab()
            pixmap.save(img_path, "PNG")

            c = canvas.Canvas(file_path, pagesize=letter)
            width, height = letter
            left_x = 50
            content_w = width - 100
            bottom_margin = 50

            c.setFont("Helvetica-Bold", 18)
            c.drawString(left_x, height - 45, "Carta Astral")

            y = height - 66
            c.setFont("Helvetica", 10)
            for line in (
                self.chart_widget.person_name,
                self.chart_widget.person_date,
                self.chart_widget.person_time,
                self.chart_widget.person_place,
            ):
                if line:
                    c.drawString(left_x, y, str(line))
                    y -= 14

            y -= 8
            img_w = max(1, pixmap.width())
            img_h = max(1, pixmap.height())
            max_h = max(140, y - 240)
            scale = min(content_w / img_w, max_h / img_h, 1.0)
            draw_w = img_w * scale
            draw_h = img_h * scale
            draw_x = left_x + (content_w - draw_w) / 2
            draw_y = y - draw_h
            c.drawImage(
                img_path, draw_x, draw_y,
                width=draw_w, height=draw_h, preserveAspectRatio=True
            )

            text_y = draw_y - 20
            if self.last_chart_data:
                if text_y < 110:
                    c.showPage()
                    text_y = height - 50

                c.setFont("Helvetica-Bold", 10)
                asc_sign, asc_deg = self.last_chart_data["ascendant"]
                c.drawString(left_x, text_y, f"Ascendente: {asc_sign} {asc_deg:.2f}°")
                text_y -= 14

                c.setFont("Helvetica", 9)
                for p in PLANET_NAMES:
                    if text_y < bottom_margin:
                        c.showPage()
                        c.setFont("Helvetica", 9)
                        text_y = height - 50
                    sign, deg = self.last_chart_data["planets"][p]
                    c.drawString(left_x, text_y, f"{PLANET_NAMES_ES[p]}: {sign} {deg:.2f}°")
                    text_y -= 12

            ai_text = self.ai_output_text.toPlainText().strip()
            if ai_text:
                text_y -= 14
                if text_y < 80:
                    c.showPage()
                    text_y = height - 50

                c.setFont("Helvetica-Bold", 12)
                c.drawString(left_x, text_y, "Interpretación de la Carta")
                text_y -= 18

                c.setFont("Helvetica", 10)
                wrapped_lines = []
                for paragraph in ai_text.splitlines():
                    if not paragraph.strip():
                        wrapped_lines.append("")
                    else:
                        wrapped_lines.extend(
                            simpleSplit(paragraph, "Helvetica", 10, content_w)
                        )

                self._draw_wrapped_lines(
                    c, wrapped_lines, left_x, text_y,
                    line_height=13, bottom_margin=bottom_margin, page_size=letter
                )

            c.save()
            self.status_bar.showMessage(f"PDF guardado en: {file_path}", 5000)
            QMessageBox.information(
                self, "PDF generado", f"La carta astral se guardó en:\n{file_path}"
            )
        except Exception as e:
            QMessageBox.critical(
                self, "Error", f"No se pudo generar el PDF:\n{str(e)}"
            )
        finally:
            if self.chart_widget.dark_mode != prev_dark:
                self.chart_widget.set_dark_mode(prev_dark)
                self.chart_widget.update()
            try:
                Path(img_path).unlink(missing_ok=True)
            except Exception:
                pass


def main():
    app = QApplication(sys.argv)
    window = AstralChartApp()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
