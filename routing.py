"""Pune mock data. Use the last known location before a requested window."""

from math import asin, cos, radians, sin, sqrt

ZONES = [
    "Aundh",
    "Kothrud",
    "Camp",
    "Baner",
    "Shivajinagar",
    "Hadapsar",
    "Deccan",
    "Wakad",
    "Kharadi",
    "Pashan",
    "Yerawada",
    "Karve Nagar",
    "Swargate",
    "Viman Nagar",
]
POINTS = [
    (18.56, 73.81),
    (18.51, 73.80),
    (18.51, 73.88),
    (18.56, 73.78),
    (18.53, 73.85),
    (18.50, 73.93),
    (18.516, 73.84),
    (18.6, 73.76),
    (18.55, 73.95),
    (18.54, 73.79),
    (18.55, 73.89),
    (18.49, 73.81),
    (18.50, 73.86),
    (18.57, 73.91),
]


def km(a, b):
    lat, lon = map(radians, POINTS[a])
    x, y = map(radians, POINTS[b])
    return round(
        12742
        * asin(
            sqrt(sin((lat - x) / 2) ** 2 + cos(lat) * cos(x) * sin((lon - y) / 2) ** 2)
        ),
        2,
    )


def options(c, shift, cid, target, free):
    scores = []
    for tech in free:
        prev = c.execute(
            "SELECT customer FROM schedule WHERE shift=%s AND tech=%s AND slot<%s AND customer<>%s ORDER BY slot DESC LIMIT 1",
            (shift, tech, target, cid),
        ).fetchone()
        origin = prev["customer"] if prev else tech
        scores.append(
            dict(
                tech=tech,
                origin=ZONES[origin],
                destination=ZONES[cid],
                km=km(origin, cid),
            )
        )
    return sorted(scores, key=lambda item: (item["km"], item["tech"]))
