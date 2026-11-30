"""WGS84 spherical geodesy for station links and demo distance/bearing.

Pure standard library: no network calls, no external services, no paid
dependencies. Results are great-circle estimates on a spherical Earth,
not precise ellipsoidal geodesy; the UI and docs label them accordingly.
"""
from math import asin, atan2, cos, degrees, isfinite, pi, radians, sin, sqrt

# Mean Earth radius used for spherical great-circle estimates (km).
EARTH_RADIUS_KM = 6371.0088


def validate_position(latitude, longitude):
    """Raise ValueError unless both values are finite, numeric and in range."""
    for name, value, limit in (("latitude", latitude, 90.0), ("longitude", longitude, 180.0)):
        if isinstance(value, bool) or type(value) not in (int, float):
            raise ValueError(f"Invalid {name}")
        if not isfinite(value) or not -limit <= value <= limit:
            raise ValueError(f"Invalid {name}")


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance in kilometres between two WGS84 positions."""
    validate_position(lat1, lon1)
    validate_position(lat2, lon2)
    p1, p2 = radians(lat1), radians(lat2)
    d_phi = radians(lat2 - lat1)
    d_lambda = radians(lon2 - lon1)
    a = sin(d_phi / 2) ** 2 + cos(p1) * cos(p2) * sin(d_lambda / 2) ** 2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(min(1.0, a)))


def initial_bearing_deg(lat1, lon1, lat2, lon2):
    """Forward azimuth in degrees (0-360) from position 1 to position 2."""
    validate_position(lat1, lon1)
    validate_position(lat2, lon2)
    p1, p2 = radians(lat1), radians(lat2)
    d_lambda = radians(lon2 - lon1)
    y = sin(d_lambda) * cos(p2)
    x = cos(p1) * sin(p2) - sin(p1) * cos(p2) * cos(d_lambda)
    return (degrees(atan2(y, x)) + 360.0) % 360.0


def great_circle_points(lat1, lon1, lat2, lon2, count=25):
    """Return `count` points interpolated along the great-circle path.

    Used by the map layer to draw link paths as geodesic curves instead of
    straight screen lines. The first and last points equal the inputs.
    """
    validate_position(lat1, lon1)
    validate_position(lat2, lon2)
    if type(count) is not int or count < 2:
        raise ValueError("count must be an integer of at least 2")
    p1, p2, l1, l2 = radians(lat1), radians(lat2), radians(lon1), radians(lon2)
    d_lambda = l2 - l1
    central = 2 * asin(min(1.0, sqrt(sin((p2 - p1) / 2) ** 2
                                     + cos(p1) * cos(p2) * sin(d_lambda / 2) ** 2)))
    if central < 1e-12:
        return [(float(lat1), float(lon1))] * count
    points = []
    for i in range(count):
        f = i / (count - 1)
        a = sin((1 - f) * central) / sin(central)
        b = sin(f * central) / sin(central)
        x = a * cos(p1) * cos(l1) + b * cos(p2) * cos(l2)
        y = a * cos(p1) * sin(l1) + b * cos(p2) * sin(l2)
        z = a * sin(p1) + b * sin(p2)
        points.append((degrees(atan2(z, sqrt(x * x + y * y))), degrees(atan2(y, x))))
    return points
