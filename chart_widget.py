import math
from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPainter, QPen, QColor, QFont

from calculator import (
    ZODIAC_SIGNS, SIGN_SYMBOLS, PLANET_SYMBOLS, PLANET_NAMES, get_sign_and_degree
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
        self.setMinimumSize(400, 400)

    def set_data(self, planets, ascendant, houses, person_name="", person_date="", person_time="", person_place=""):
        self.planets = planets
        self.ascendant = ascendant
        self.houses = houses
        self.person_name = person_name
        self.person_date = person_date
        self.person_time = person_time
        self.person_place = person_place
        self.calculate_aspects()
        self.update()

    def set_dark_mode(self, dark_mode):
        self.dark_mode = dark_mode
        self.update()

    def calculate_aspects(self):
        self.aspects = []
        orb = 8.0
        aspect_types = [
            (0, "Conjunción", QColor(100, 149, 237)),
            (60, "Sextil", QColor(186, 85, 211)),
            (90, "Cuadratura", QColor(255, 140, 0)),
            (120, "Trígono", QColor(50, 205, 50)),
            (180, "Oposición", QColor(220, 20, 60))
        ]

        names = list(self.planets.keys())
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                p1 = self.planets[names[i]]
                p2 = self.planets[names[j]]
                diff = abs(p1 - p2)
                if diff > 180:
                    diff = 360 - diff

                for angle, name, color in aspect_types:
                    if abs(diff - angle) <= orb:
                        self.aspects.append((names[i], names[j], angle, name, color))
                        break

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()
        cx = w // 2
        cy = h // 2
        radius = min(w, h) // 2 - 40

        if self.dark_mode:
            bg_color = QColor("#0f0f1a")
            text_color = QColor("#ffffff")
            secondary_color = QColor("#aaaaaa")
            border_color = QColor("#e0e0e0")
            title_color = QColor("#ffffff")
            card_bg = QColor("#2d2d44")
            input_bg = QColor("#1a1a2e")
            input_border = QColor("#444466")
            button_bg = QColor("#16213e")
            button_hover = QColor("#0f3460")
        else:
            bg_color = QColor("#f0f0f0")
            text_color = QColor("#1a1a1a")
            secondary_color = QColor("#555555")
            border_color = QColor("#333333")
            title_color = QColor("#000000")
            card_bg = QColor("#ffffff")
            input_bg = QColor("#ffffff")
            input_border = QColor("#cccccc")
            button_bg = QColor("#e0e0e0")
            button_hover = QColor("#d0d0d0")

        painter.fillRect(self.rect(), bg_color)

        painter.setPen(QPen(border_color, 2))
        painter.drawEllipse(cx - radius, cy - radius, radius * 2, radius * 2)

        for i in range(12):
            angle = i * 30.0
            rad = math.radians(180 - angle)
            x = cx + radius * math.cos(rad)
            y = cy - radius * math.sin(rad)
            painter.drawLine(cx, cy, int(x), int(y))

            sign_rad = math.radians(180 - (angle + 15))
            sx = cx + (radius * 0.82) * math.cos(sign_rad)
            sy = cy - (radius * 0.82) * math.sin(sign_rad)
            painter.setFont(QFont("Segoe UI Symbol", 14))
            painter.setPen(QColor("#ffd700"))
            painter.drawText(int(sx) - 20, int(sy) - 20, 40, 40, Qt.AlignmentFlag.AlignCenter, SIGN_SYMBOLS[i])

            sign_rad_name = math.radians(180 - angle)
            nx = cx + (radius * 0.92) * math.cos(sign_rad_name)
            ny = cy - (radius * 0.92) * math.sin(sign_rad_name)
            painter.setFont(QFont("Arial", 8))
            painter.setPen(secondary_color)
            painter.drawText(int(nx) - 20, int(ny) - 8, 40, 16, Qt.AlignmentFlag.AlignCenter, ZODIAC_SIGNS[i][:3].upper())

        painter.setPen(QPen(QColor("#ffd700"), 1, Qt.PenStyle.DashLine))
        for i, house in enumerate(self.houses):
            rad = math.radians(180 - house)
            x = cx + radius * math.cos(rad)
            y = cy - radius * math.sin(rad)
            painter.drawLine(cx, cy, int(x), int(y))

            h_rad = math.radians(180 - house)
            hx = cx + (radius * 0.35) * math.cos(h_rad)
            hy = cy - (radius * 0.35) * math.sin(h_rad)
            painter.setFont(QFont("Arial", 8))
            painter.setPen(QColor("#ffd700"))
            painter.drawText(int(hx) - 8, int(hy) - 8, 16, 16, Qt.AlignmentFlag.AlignCenter, str(i + 1))

        for p1_name, p2_name, angle, name, color in self.aspects:
            p1 = self.planets[p1_name]
            p2 = self.planets[p2_name]
            r1 = radius * 0.45
            rad1 = math.radians(180 - p1)
            x1 = cx + r1 * math.cos(rad1)
            y1 = cy - r1 * math.sin(rad1)

            rad2 = math.radians(180 - p2)
            x2 = cx + r1 * math.cos(rad2)
            y2 = cy - r1 * math.sin(rad2)

            painter.setPen(QPen(color, 1, Qt.PenStyle.DashLine))
            painter.drawLine(int(x1), int(y1), int(x2), int(y2))

        r_planet = radius * 0.55
        planet_positions = []
        for name, pos in self.planets.items():
            rad = math.radians(180 - pos)
            x = cx + r_planet * math.cos(rad)
            y = cy - r_planet * math.sin(rad)
            planet_positions.append((name, x, y, pos))

            painter.setPen(QPen(QColor("#ffffff"), 2))
            painter.setBrush(QColor("#2d2d44"))
            painter.drawEllipse(int(x) - 12, int(y) - 12, 24, 24)

            painter.setFont(QFont("Segoe UI Symbol", 12))
            painter.setPen(QColor("#ffd700"))
            symbol = PLANET_SYMBOLS.get(name, name[:2])
            painter.drawText(int(x) - 12, int(y) - 12, 24, 24, Qt.AlignmentFlag.AlignCenter, symbol)

        asc_rad = math.radians(180 - self.ascendant)
        asc_x = cx + radius * math.cos(asc_rad)
        asc_y = cy - radius * math.sin(asc_rad)
        painter.setPen(QPen(QColor("#00ff00"), 2))
        painter.setBrush(QColor("#00ff00"))
        painter.drawEllipse(int(asc_x) - 5, int(asc_y) - 5, 10, 10)
        painter.setFont(QFont("Arial", 9))
        painter.setPen(QColor("#00ff00"))
        painter.drawText(int(asc_x) + 8, int(asc_y) + 4, "ASC")

        painter.setPen(title_color)
        painter.setFont(QFont("Arial", 16, QFont.Weight.Bold))
        painter.drawText(self.rect().adjusted(0, 5, 0, 0), Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter, "Carta Astral")

        if self.person_name:
            painter.setPen(text_color)
            painter.setFont(QFont("Arial", 10))
            painter.drawText(self.rect().adjusted(10, 25, 0, 0), Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft, self.person_name)

        info_text = ""
        if self.person_date:
            info_text += self.person_date
        if self.person_time:
            info_text += (" " if info_text else "") + self.person_time
        if info_text:
            painter.setPen(secondary_color)
            painter.setFont(QFont("Arial", 9))
            painter.drawText(self.rect().adjusted(10, 40, 0, 0), Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft, info_text)

        if self.person_place:
            painter.setPen(secondary_color)
            painter.setFont(QFont("Arial", 9))
            painter.drawText(self.rect().adjusted(10, 55, 0, 0), Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft, self.person_place)
