import math

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QWidget

from calculator import (
    PLANET_NAMES, PLANET_SYMBOLS, SIGN_SYMBOLS, ZODIAC_SIGNS, get_sign_and_degree
)


class ChartWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.planets = {}
        self.ascendant = 0.0
        self.houses = []
        self.aspects = []
        self.person_name = ""
        self.person_date = ""
        self.person_time = ""
        self.person_place = ""
        self.dark_mode = True
        self.setMinimumSize(420, 420)

    def set_data(
        self,
        planets,
        ascendant,
        houses,
        person_name="",
        person_date="",
        person_time="",
        person_place="",
    ):
        self.planets = dict(planets) if planets else {}
        self.ascendant = float(ascendant) % 360.0
        self.houses = list(houses) if houses else []
        self.person_name = person_name
        self.person_date = person_date
        self.person_time = person_time
        self.person_place = person_place
        self.calculate_aspects()
        self.update()

    def set_dark_mode(self, dark_mode):
        self.dark_mode = bool(dark_mode)
        self.update()

    def calculate_aspects(self):
        self.aspects = []
        orb = 8.0
        aspect_types = [
            (0, "Conjunción", QColor(100, 149, 237)),
            (60, "Sextil", QColor(186, 85, 211)),
            (90, "Cuadratura", QColor(255, 140, 0)),
            (120, "Trígono", QColor(50, 205, 50)),
            (180, "Oposición", QColor(220, 20, 60)),
        ]

        names = list(self.planets.keys())
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                p1 = self.planets[names[i]]
                p2 = self.planets[names[j]]
                diff = abs(p1 - p2)
                if diff > 180.0:
                    diff = 360.0 - diff

                for angle, aspect_name, color in aspect_types:
                    if abs(diff - angle) <= orb:
                        self.aspects.append((names[i], names[j], angle, aspect_name, color))
                        break

    def _angular_diff(self, a, b):
        diff = abs((a - b) % 360.0)
        return 360.0 - diff if diff > 180.0 else diff

    def _compute_planet_radii(self, base_radius):
        radii = {}
        placed_angles = []
        levels = [0.53, 0.64, 0.43]

        for name, lon in self.planets.items():
            level_idx = 0
            for idx, r_mult in enumerate(levels):
                conflict = False
                for prev_lon, prev_idx in placed_angles:
                    if prev_idx == idx and self._angular_diff(lon, prev_lon) < 12.0:
                        conflict = True
                        break
                if not conflict:
                    level_idx = idx
                    break
            radii[name] = base_radius * levels[level_idx]
            placed_angles.append((lon, level_idx))
        return radii

    def _point_on_circle(self, cx, cy, radius, deg_lon):
        rad = math.radians(180.0 - deg_lon)
        x = cx + radius * math.cos(rad)
        y = cy - radius * math.sin(rad)
        return int(round(x)), int(round(y))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()
        top_margin = 76
        cx = w // 2
        cy = top_margin + max(120, (h - top_margin - 24) // 2)
        radius = max(80, min(w // 2 - 36, (h - top_margin - 24) // 2))

        if self.dark_mode:
            bg_color = QColor("#0f0f1a")
            text_color = QColor("#ffffff")
            secondary_color = QColor("#b0b0c8")
            deg_color = QColor("#e2e8f0")
            border_color = QColor("#d8d8e8")
            planet_fill = QColor("#2d2d44")
            planet_border = QColor("#ffffff")
            gold_color = QColor("#ffd700")
            asc_color = QColor("#32cd32")
        else:
            bg_color = QColor("#f4f4f8")
            text_color = QColor("#1a1a1a")
            secondary_color = QColor("#555555")
            deg_color = QColor("#1e293b")
            border_color = QColor("#333333")
            planet_fill = QColor("#ffffff")
            planet_border = QColor("#222222")
            gold_color = QColor("#b8860b")
            asc_color = QColor("#15803d")

        painter.fillRect(self.rect(), bg_color)

        # Círculo exterior e interior
        painter.setPen(QPen(border_color, 2))
        painter.drawEllipse(cx - radius, cy - radius, radius * 2, radius * 2)

        inner_r = int(radius * 0.72)
        painter.setPen(QPen(border_color, 1))
        painter.drawEllipse(cx - inner_r, cy - inner_r, inner_r * 2, inner_r * 2)

        # Divisiones de los 12 signos
        for i in range(12):
            start_deg = i * 30.0
            x1, y1 = self._point_on_circle(cx, cy, inner_r, start_deg)
            x2, y2 = self._point_on_circle(cx, cy, radius, start_deg)
            painter.setPen(QPen(border_color, 1))
            painter.drawLine(x1, y1, x2, y2)

            sx, sy = self._point_on_circle(cx, cy, radius * 0.80, start_deg + 15.0)
            painter.setFont(QFont("Segoe UI Symbol", 13))
            painter.setPen(gold_color)
            painter.drawText(sx - 18, sy - 18, 36, 36, Qt.AlignmentFlag.AlignCenter, SIGN_SYMBOLS[i])

            nx, ny = self._point_on_circle(cx, cy, radius * 0.92, start_deg + 15.0)
            painter.setFont(QFont("Arial", 7, QFont.Weight.Bold))
            painter.setPen(secondary_color)
            painter.drawText(nx - 22, ny - 8, 44, 16, Qt.AlignmentFlag.AlignCenter, ZODIAC_SIGNS[i][:3].upper())

        # Cúspides de casas
        for i, house_lon in enumerate(self.houses):
            hx1, hy1 = self._point_on_circle(cx, cy, radius * 0.25, house_lon)
            hx2, hy2 = self._point_on_circle(cx, cy, inner_r, house_lon)
            painter.setPen(QPen(gold_color, 1, Qt.PenStyle.DashLine))
            painter.drawLine(hx1, hy1, hx2, hy2)

            num_x, num_y = self._point_on_circle(cx, cy, radius * 0.32, (house_lon + 15.0) % 360.0)
            painter.setFont(QFont("Arial", 8))
            painter.setPen(gold_color)
            painter.drawText(num_x - 10, num_y - 10, 20, 20, Qt.AlignmentFlag.AlignCenter, str(i + 1))

        # Líneas de aspectos
        aspect_r = radius * 0.36
        for p1_name, p2_name, _angle, _aspect_name, color in self.aspects:
            if p1_name not in self.planets or p2_name not in self.planets:
                continue
            ax1, ay1 = self._point_on_circle(cx, cy, aspect_r, self.planets[p1_name])
            ax2, ay2 = self._point_on_circle(cx, cy, aspect_r, self.planets[p2_name])
            pen = QPen(color, 1, Qt.PenStyle.DashLine)
            pen.setWidthF(1.2)
            painter.setPen(pen)
            painter.drawLine(ax1, ay1, ax2, ay2)

        # Planetas y grados dentro del signo
        planet_radii = self._compute_planet_radii(radius)
        placed_deg_labels = []

        for name in PLANET_NAMES:
            if name not in self.planets:
                continue
            lon = self.planets[name]
            pr = planet_radii.get(name, radius * 0.54)
            px, py = self._point_on_circle(cx, cy, pr, lon)

            painter.setPen(QPen(planet_border, 1.5))
            painter.setBrush(planet_fill)
            painter.drawEllipse(px - 11, py - 11, 22, 22)

            painter.setFont(QFont("Segoe UI Symbol", 11))
            painter.setPen(gold_color)
            symbol = PLANET_SYMBOLS.get(name, name[:2])
            painter.drawText(px - 11, py - 11, 22, 22, Qt.AlignmentFlag.AlignCenter, symbol)

            # Etiqueta del grado dentro del signo (ej: 20.4°)
            _sign, _sym, deg = get_sign_and_degree(lon)
            deg_text = f"{deg:.1f}°"

            # Pequeño ajuste radial si otra etiqueta de grado está muy cerca en ángulo
            label_offset_r = 17.0
            for prev_lon, prev_off in placed_deg_labels:
                if self._angular_diff(lon, prev_lon) < 10.0 and abs(label_offset_r - prev_off) < 10.0:
                    label_offset_r += 11.0
            placed_deg_labels.append((lon, label_offset_r))

            lx, ly = self._point_on_circle(cx, cy, pr + label_offset_r, lon)
            painter.setFont(QFont("Arial", 7, QFont.Weight.Bold))
            painter.setPen(deg_color)
            painter.drawText(lx - 18, ly - 7, 36, 14, Qt.AlignmentFlag.AlignCenter, deg_text)

        # Marcador de Ascendente
        asc_x, asc_y = self._point_on_circle(cx, cy, radius, self.ascendant)
        painter.setPen(QPen(asc_color, 2))
        painter.setBrush(asc_color)
        painter.drawEllipse(asc_x - 5, asc_y - 5, 10, 10)

        label_x = min(w - 42, max(8, asc_x + 8))
        label_y = min(h - 16, max(16, asc_y + 4))
        painter.setFont(QFont("Arial", 8, QFont.Weight.Bold))
        painter.setPen(asc_color)
        painter.drawText(label_x, label_y, "ASC")

        # Encabezados superiores
        painter.setPen(text_color)
        painter.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        painter.drawText(10, 6, w - 20, 22, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter, "Carta Astral")

        left_y = 26
        if self.person_name:
            painter.setPen(text_color)
            painter.setFont(QFont("Arial", 10, QFont.Weight.Bold))
            painter.drawText(12, left_y, self.person_name)
            left_y += 15

        dt_line = " ".join(part for part in (self.person_date, self.person_time) if part)
        if dt_line:
            painter.setPen(secondary_color)
            painter.setFont(QFont("Arial", 9))
            painter.drawText(12, left_y, dt_line)
            left_y += 14

        if self.person_place:
            painter.setPen(secondary_color)
            painter.setFont(QFont("Arial", 9))
            painter.drawText(12, left_y, self.person_place)
