import math
from datetime import datetime, timedelta
import ephem

ZODIAC_SIGNS = [
    "Aries", "Tauro", "Géminis", "Cáncer", "Leo", "Virgo",
    "Libra", "Escorpio", "Sagitario", "Capricornio", "Acuario", "Piscis"
]

SIGN_SYMBOLS = [
    "♈", "♉", "♊", "♋", "♌", "♍",
    "♎", "♏", "♐", "♑", "♒", "♓"
]

PLANET_NAMES = ['Sun', 'Moon', 'Mercury', 'Venus', 'Mars', 'Jupiter', 'Saturn']
PLANET_SYMBOLS = {
    'Sun': '☉', 'Moon': '☽', 'Mercury': '☿', 'Venus': '♀',
    'Mars': '♂', 'Jupiter': '♃', 'Saturn': '♄'
}

PLANET_NAMES_ES = {
    'Sun': 'Sol', 'Moon': 'Luna', 'Mercury': 'Mercurio',
    'Venus': 'Venus', 'Mars': 'Marte', 'Jupiter': 'Júpiter', 'Saturn': 'Saturno'
}


def get_planet_position(planet_name, observer):
    body = getattr(ephem, planet_name)()
    body.compute(observer)
    ecl = ephem.Ecliptic(body)
    return math.degrees(float(ecl.lon)) % 360.0


def calculate_ascendant(observer):
    # En pyephem, observer.sidereal_time() ya está en radianes (RAMC)
    ramc_rad = float(observer.sidereal_time())
    lat_rad = float(observer.lat)
    eps_rad = math.radians(23.4392911)

    y = -math.cos(ramc_rad)
    x = math.sin(ramc_rad) * math.cos(eps_rad) + math.tan(lat_rad) * math.sin(eps_rad)
    return math.degrees(math.atan2(y, x)) % 360.0


def calculate_chart(year, month, day, hour, minute, utc_offset, lat, lon):
    naive_dt = datetime(year, month, day, hour, minute)
    utc_dt = naive_dt - timedelta(hours=utc_offset)

    obs = ephem.Observer()
    obs.lat = str(lat)
    obs.lon = str(lon)
    obs.date = utc_dt

    planets = {}
    for p in PLANET_NAMES:
        planets[p] = get_planet_position(p, obs)

    ascendant = calculate_ascendant(obs)
    houses = [(ascendant + i * 30.0) % 360.0 for i in range(12)]

    return planets, ascendant, houses


def get_sign_and_degree(longitude):
    longitude = longitude % 360.0
    sign_index = int(longitude // 30)
    degree = longitude - sign_index * 30
    return ZODIAC_SIGNS[sign_index], SIGN_SYMBOLS[sign_index], degree
