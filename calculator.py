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
    planet = getattr(ephem, planet_name)()
    planet.compute(observer)
    return float(planet.hlong) * 180.0 / math.pi


def calculate_ascendant(observer):
    st = observer.sidereal_time()
    lst = float(st)

    lat = float(observer.lat)
    eps = 23.4392911

    lst_rad = math.radians(lst * 15.0)
    lat_rad = math.radians(lat)

    asc_rad = math.atan2(
        -math.cos(lst_rad),
        math.sin(lst_rad) * math.cos(math.radians(eps)) + math.tan(lat_rad) * math.sin(math.radians(eps))
    )
    return math.degrees(asc_rad) % 360.0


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
