import sys
import json
import os
from datetime import datetime
from pathlib import Path
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QFormLayout, QLineEdit, QDateEdit, QTimeEdit, QDoubleSpinBox,
    QPushButton, QTextEdit, QLabel, QSpinBox, QMessageBox, QDialog,
    QCheckBox, QWidget, QFileDialog, QStatusBar
)
from PyQt6.QtCore import QDate, QTime, Qt, QTimer, QSize
from PyQt6.QtGui import QFont, QClipboard, QAction, QIcon
from PyQt6.QtWebEngineWidgets import QWebEngineView
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

PROGRAM_NAME = 'Astro Plotter'
PROGRAM_VERSION = '1.0.0'
PROGRAM_DESCRIPTION = 'Generador de Carta Astral\ncon prompt para IA\n\nProgram by edfasano70'

try:
    from timezonefinder import TimezoneFinder
    from zoneinfo import ZoneInfo
    _HAS_TZ = True
    _TZ_FINDER = TimezoneFinder()
except Exception:
    _HAS_TZ = False

from calculator import calculate_chart, get_sign_and_degree, PLANET_NAMES, PLANET_NAMES_ES, SIGN_SYMBOLS
from chart_widget import ChartWidget


class MapDialog(QDialog):
    def __init__(self, lat, lon, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Seleccionar ubicación en el mapa")
        self.setGeometry(100, 100, 900, 600)
        self.result_lat = lat
        self.result_lon = lon

        layout = QVBoxLayout(self)
        self.web_view = QWebEngineView()
        layout.addWidget(self.web_view)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        accept_btn = QPushButton("Usar esta ubicación")
        accept_btn.clicked.connect(self.accept)
        btn_layout.addWidget(accept_btn)
        layout.addLayout(btn_layout)

        self.check_timer = QTimer(self)
        self.check_timer.timeout.connect(self.check_title)
        self.check_timer.start(500)
        self.load_map()

    def load_map(self):
        import folium
        m = folium.Map(location=[self.result_lat, self.result_lon], zoom_start=10, control_scale=True)
        folium.Marker(
            [self.result_lat, self.result_lon],
            draggable=True,
            popup="Ubicación de nacimiento"
        ).add_to(m)

        html = m.get_root().render()

        js_script = """
        <script>
        document.addEventListener('DOMContentLoaded', function() {
            setTimeout(function() {
                function findMap() {
                    for (var key in window) {
                        try {
                            if (window[key] instanceof L.Map) {
                                return window[key];
                            }
                        } catch(e) {}
                    }
                    return null;
                }
                var map = findMap();
                if (map) {
                    map.on('click', function(e) {
                        map.panTo(e.latlng);
                    });
                    var marker = null;
                    map.eachLayer(function(layer) {
                        if (layer instanceof L.Marker) {
                            marker = layer;
                        }
                    });
                    if (marker) {
                        marker.on('dragend', function(e) {
                            var pos = e.target.getLatLng();
                            map.panTo(pos);
                        });
                    }
                }
            }, 1000);
        });
        </script>
        """
        html = html.replace('</body>', js_script + '</body>')
        self.web_view.setHtml(html)

    def check_title(self):
        js = """
        (function() {
            for (var key in window) {
                try {
                    if (window[key] instanceof L.Map) {
                        var center = window[key].getCenter();
                        return center.lat + ';' + center.lng;
                    }
                } catch(e) {}
            }
            return null;
        })();
        """
        self.web_view.page().runJavaScript(js, self.on_js_result)

    def on_js_result(self, result):
        if result and ';' in result:
            parts = result.split(';')
            try:
                lat = float(parts[0])
                lon = float(parts[1])
                if lat != self.result_lat or lon != self.result_lon:
                    self.result_lat = lat
                    self.result_lon = lon
            except (ValueError, IndexError):
                pass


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
        title_font = QFont("Arial", 14, QFont.Weight.Bold)
        title_label.setFont(title_font)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title_label)

        version_label = QLabel(f"Versión {PROGRAM_VERSION}", self)
        version_font = QFont("Arial", 10, QFont.Weight.Bold)
        version_label.setFont(version_font)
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
        self.setGeometry(100, 100, 1100, 750)
        icon_path = Path(__file__).parent / "icon.png"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))
        self.dark_mode = True
        self.state_file = Path.home() / ".astral_chart_state.json"
        self._pending_state = {}
        self.setup_ui()
        self.load_state()
        self.apply_theme()

    def setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)

        form_panel = QWidget()
        form_layout = QVBoxLayout(form_panel)
        form_panel.setFixedWidth(300)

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
        form.addRow("Fecha:", self.date_input)

        self.time_input = QTimeEdit()
        self.time_input.setTime(QTime.currentTime())
        form.addRow("Hora:", self.time_input)

        self.utc_offset = QSpinBox()
        self.utc_offset.setRange(-12, 14)
        self.utc_offset.setValue(0)
        self.utc_offset.setSuffix(" h")
        
        self.utc_auto_checkbox = QCheckBox("Auto")
        self.utc_auto_checkbox.setChecked(True)
        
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
        self.lat_input.valueChanged.connect(self.on_coords_changed)
        form.addRow("Latitud:", self.lat_input)

        self.lon_input = QDoubleSpinBox()
        self.lon_input.setRange(-180, 180)
        self.lon_input.setValue(-3.7038)
        self.lon_input.setDecimals(4)
        self.lon_input.valueChanged.connect(self.on_coords_changed)
        form.addRow("Longitud:", self.lon_input)

        map_btn = QPushButton("Seleccionar en mapa")
        map_btn.clicked.connect(self.open_map)
        form.addRow("", map_btn)

        form_layout.addLayout(form)

        generate_btn = QPushButton("Generar Carta Astral")
        generate_btn.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        generate_btn.clicked.connect(self.generate_chart)
        form_layout.addWidget(generate_btn)

        pdf_btn = QPushButton("Generar PDF")
        pdf_btn.setFont(QFont("Arial", 10))
        pdf_btn.clicked.connect(self.generate_pdf)
        form_layout.addWidget(pdf_btn)

        self.info_text = QTextEdit()
        self.info_text.setReadOnly(True)
        self.info_text.setFont(QFont("Courier", 10))
        form_layout.addWidget(self.info_text)

        interp_title = QLabel("Prompt para IA")
        interp_title.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        form_layout.addWidget(interp_title)

        self.interpretation_text = QTextEdit()
        self.interpretation_text.setReadOnly(True)
        self.interpretation_text.setFont(QFont("Arial", 10))
        form_layout.addWidget(self.interpretation_text)

        copy_btn = QPushButton("Copiar prompt")
        copy_btn.clicked.connect(self.copy_prompt)
        form_layout.addWidget(copy_btn)

        main_layout.addWidget(form_panel)

        self.chart_widget = ChartWidget()
        main_layout.addWidget(self.chart_widget, stretch=1)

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

    def show_about(self):
        dialog = AboutDialog(self)
        dialog.exec()

    def load_state(self):
        try:
            if self.state_file.exists():
                with open(self.state_file, "r", encoding="utf-8") as f:
                    state = json.load(f)
                geo = state.get("geometry", {})
                if geo:
                    self.setGeometry(geo.get("x", 100), geo.get("y", 100), geo.get("w", 1100), geo.get("h", 750))
                self.dark_mode = state.get("dark_mode", True)
                data = state.get("form_data", {})
                if data:
                    if "name" in data and hasattr(self, "name_input"):
                        self.name_input.setText(data["name"])
                    if "date" in data and hasattr(self, "date_input"):
                        d = QDate.fromString(data["date"], "dd/MM/yyyy")
                        if d.isValid():
                            self.date_input.setDate(d)
                    if "time" in data and hasattr(self, "time_input"):
                        t = QTime.fromString(data["time"], "HH:mm")
                        if t.isValid():
                            self.time_input.setTime(t)
                    if "utc_offset" in data and hasattr(self, "utc_offset"):
                        self.utc_offset.setValue(int(data["utc_offset"]))
                    if "lat" in data and hasattr(self, "lat_input"):
                        self.lat_input.setValue(float(data["lat"]))
                    if "lon" in data and hasattr(self, "lon_input"):
                        self.lon_input.setValue(float(data["lon"]))
        except Exception:
            pass

    def apply_theme(self):
        if self.dark_mode:
            self.setStyleSheet("""
                QMainWindow, QWidget {
                    background-color: #1e1e2e;
                    color: #ffffff;
                }
                QLineEdit, QDateEdit, QTimeEdit, QDoubleSpinBox, QSpinBox, QTextEdit {
                    background-color: #2d2d44;
                    color: #ffffff;
                    border: 1px solid #444466;
                    padding: 4px;
                    border-radius: 4px;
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
                QLabel {
                    color: #ffffff;
                }
                QCheckBox {
                    color: #ffffff;
                }
                QToolBar {
                    background-color: #252535;
                    border: 1px solid #444466;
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
                QLineEdit, QDateEdit, QTimeEdit, QDoubleSpinBox, QSpinBox, QTextEdit {
                    background-color: #ffffff;
                    color: #1a1a1a;
                    border: 1px solid #cccccc;
                    padding: 4px;
                    border-radius: 4px;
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
                QLabel {
                    color: #1a1a1a;
                }
                QCheckBox {
                    color: #1a1a1a;
                }
                QToolBar {
                    background-color: #e0e0e0;
                    border: 1px solid #cccccc;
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

    def load_state(self):
        try:
            if self.state_file.exists():
                with open(self.state_file, "r", encoding="utf-8") as f:
                    state = json.load(f)
                geo = state.get("geometry", {})
                if geo:
                    self.setGeometry(geo.get("x", 100), geo.get("y", 100), geo.get("w", 1100), geo.get("h", 750))
                self.dark_mode = state.get("dark_mode", True)
                data = state.get("form_data", {})
                if data:
                    if "name" in data and hasattr(self, "name_input"):
                        self.name_input.setText(data["name"])
                    if "date" in data and hasattr(self, "date_input"):
                        d = QDate.fromString(data["date"], "dd/MM/yyyy")
                        if d.isValid():
                            self.date_input.setDate(d)
                    if "time" in data and hasattr(self, "time_input"):
                        t = QTime.fromString(data["time"], "HH:mm")
                        if t.isValid():
                            self.time_input.setTime(t)
                    if "utc_offset" in data and hasattr(self, "utc_offset"):
                        self.utc_offset.setValue(int(data["utc_offset"]))
                    if "lat" in data and hasattr(self, "lat_input"):
                        self.lat_input.setValue(float(data["lat"]))
                    if "lon" in data and hasattr(self, "lon_input"):
                        self.lon_input.setValue(float(data["lon"]))
        except Exception:
            pass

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
                    "utc_offset": self.utc_offset.value(),
                    "lat": self.lat_input.value(),
                    "lon": self.lon_input.value()
                }
            }
            with open(self.state_file, "w", encoding="utf-8") as f:
                json.dump(state, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def clear_state(self):
        if self.state_file.exists():
            self.state_file.unlink()
        self.status_bar.showMessage("Estado limpiado", 3000)

    def closeEvent(self, event):
        self.save_state()
        super().closeEvent(event)

    def on_coords_changed(self):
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
            if tz_name is None:
                return None
            tz = ZoneInfo(tz_name)
            dt_aware = dt.replace(tzinfo=tz)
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
        if dlg.exec():
            self.lat_input.setValue(dlg.result_lat)
            self.lon_input.setValue(dlg.result_lon)
            if self.utc_auto_checkbox.isChecked():
                self.update_utc_offset_from_coords()

    def build_prompt(self, name, date, time, utc_offset, lat, lon, planets, ascendant, houses):
        prompt = "Eres un astrólogo profesional con amplia experiencia en astrología psicológica y predictiva. "
        prompt += "Realiza una interpretación completa y detallada de la siguiente carta astral.\n\n"
        prompt += "INSTRUCCIONES:\n"
        prompt += "1. Estructura la interpretación en secciones claras: Ascendente, Sol, Luna, Mercurio, Venus, Marte, Júpiter, Saturno, Casas y Aspectos principales.\n"
        prompt += "2. Explica la interacción entre los planetas y su influencia en la personalidad.\n"
        prompt += "3. Incluye puntos fuertes, desafíos y recomendaciones prácticas.\n"
        prompt += "4. Usa un lenguaje claro pero profundo, evitando jerga innecesaria.\n"
        prompt += "5. Sé respetuoso y constructivo en la interpretación.\n\n"
        prompt += "--- DATOS DE LA CARTA ASTRAL ---\n"
        prompt += f"Nombre: {name}\n"
        prompt += f"Fecha de nacimiento: {date.toString('dd/MM/yyyy')}\n"
        prompt += f"Hora de nacimiento: {time.toString('HH:mm')} (UTC{utc_offset:+d})\n"
        prompt += f"Latitud: {lat:.4f}°\n"
        prompt += f"Longitud: {lon:.4f}°\n\n"
        prompt += "--- ASCENDENTE ---\n"
        asc_sign, asc_symbol, asc_deg = get_sign_and_degree(ascendant)
        prompt += f"{asc_symbol} {asc_sign} a {asc_deg:.2f}°\n\n"
        prompt += "--- POSICIONES PLANETARIAS ---\n"
        for p in PLANET_NAMES:
            sign, symbol, deg = get_sign_and_degree(planets[p])
            prompt += f"• {PLANET_NAMES_ES[p]} ({symbol}): {sign} a {deg:.2f}°\n"
        prompt += "\n--- CASAS (sistema igual) ---\n"
        for i, h in enumerate(houses):
            sign, symbol, deg = get_sign_and_degree(h)
            prompt += f"• Casa {i+1}: {symbol} {sign} a {deg:.2f}°\n"
        prompt += "\n--- ASPECTOS PRINCIPALES ---\n"
        aspects_text = self.get_aspects_text(planets)
        prompt += aspects_text + "\n"
        prompt += "--- FIN DE LA CARTA ASTRAL ---\n"
        prompt += "\nPor favor, proporciona una interpretación completa basándote en estos datos."
        return prompt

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
                p1 = planets[names[i]]
                p2 = planets[names[j]]
                diff = abs(p1 - p2)
                if diff > 180:
                    diff = 360 - diff
                for angle, name in aspect_types:
                    if abs(diff - angle) <= orb:
                        aspects_text += f"• {PLANET_NAMES_ES[names[i]]} - {PLANET_NAMES_ES[names[j]]}: {name} ({angle}°)\n"
                        break
        return aspects_text if aspects_text else "No hay aspectos principales dentro del orbe de 8°.\n"

    def copy_prompt(self):
        prompt = self.interpretation_text.toPlainText()
        if prompt:
            clipboard = QApplication.clipboard()
            clipboard.setText(prompt, QClipboard.Mode.Clipboard)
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

        info = f"<h2>Carta Astral de {name}</h2>"
        info += f"<b>Fecha:</b> {date.toString('dd/MM/yyyy')}<br>"
        info += f"<b>Hora:</b> {time.toString('HH:mm')} (UTC{utc_offset:+d})<br>"
        info += f"<b>Latitud:</b> {lat:.4f}°<br>"
        info += f"<b>Longitud:</b> {lon:.4f}°<br><br>"

        info += "<b>Ascendente:</b><br>"
        asc_sign, asc_symbol, asc_deg = get_sign_and_degree(ascendant)
        info += f"  {asc_symbol} {asc_sign} {asc_deg:.2f}°<br><br>"

        info += "<b>Planetas:</b><br>"
        for p in PLANET_NAMES:
            sign, symbol, deg = get_sign_and_degree(planets[p])
            info += f"  {symbol} {PLANET_NAMES_ES[p]}: {sign} {deg:.2f}°<br>"

        info += "<br><b>Casas (sistema igual):</b><br>"
        for i, h in enumerate(houses):
            sign, symbol, deg = get_sign_and_degree(h)
            info += f"  Casa {i+1}: {symbol} {sign} {deg:.2f}°<br>"

        self.info_text.setHtml(info)

        self.chart_widget.set_data(
            planets, ascendant, houses,
            person_name=name,
            person_date=date.toString("dd/MM/yyyy") + f" (UTC{utc_offset:+d})",
            person_time=time.toString("HH:mm"),
            person_place=f"Lat: {lat:.4f}°, Lon: {lon:.4f}°"
        )

        prompt = self.build_prompt(name, date, time, utc_offset, lat, lon, planets, ascendant, houses)
        self.interpretation_text.setPlainText(prompt)

        self.save_state()
        self.status_bar.showMessage("Carta astral generada correctamente", 3000)

    def generate_pdf(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Guardar PDF", "", "Archivos PDF (*.pdf)"
        )
        if not file_path:
            return

        try:
            c = canvas.Canvas(file_path, pagesize=letter)
            width, height = letter

            c.setFont("Helvetica-Bold", 18)
            c.drawString(50, height - 50, "Carta Astral")

            if self.chart_widget.person_name:
                c.setFont("Helvetica", 12)
                c.drawString(50, height - 70, self.chart_widget.person_name)

            c.setFont("Helvetica", 10)
            y = height - 90
            if self.chart_widget.person_date:
                c.drawString(50, y, self.chart_widget.person_date)
                y -= 15
            if self.chart_widget.person_time:
                c.drawString(50, y, self.chart_widget.person_time)
                y -= 15
            if self.chart_widget.person_place:
                c.drawString(50, y, self.chart_widget.person_place)
                y -= 30

            pixmap = self.chart_widget.grab()
            img_path = "/tmp/astral_chart_preview.png"
            pixmap.save(img_path)
            img_w = pixmap.width()
            img_h = pixmap.height()
            max_w = width - 100
            max_h = y - 60
            scale = min(max_w / img_w, max_h / img_h, 1.0)
            draw_w = img_w * scale
            draw_h = img_h * scale
            draw_x = 50 + (max_w - draw_w) / 2
            draw_y = y - draw_h - 20
            c.drawImage(img_path, draw_x, draw_y, width=draw_w, height=draw_h, preserveAspectRatio=True)
            c.save()

            self.status_bar.showMessage(f"PDF guardado en: {file_path}", 5000)
            QMessageBox.information(self, "PDF generado", f"La carta astral se guardó en:\n{file_path}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo generar el PDF:\n{str(e)}")


def main():
    app = QApplication(sys.argv)
    window = AstralChartApp()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
