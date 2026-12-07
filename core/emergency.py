"""BimSanna - emergency numbers, Maps links and safe places (owner: Haritha).

    EMERGENCY_NUMBERS                     real national numbers (shown on every result)
    hospitals_link(lat, lng)              Google Maps search for hospitals near the report
    directions_link(lat, lng)             Google Maps directions to a place
    safe_places(gn)                       safe places a GN can pick when confirming an alert

We do NOT keep our own hospital list: a wrong phone number in an emergency is dangerous,
so Google Maps finds the nearest hospital. The safe places below are DEMO entries
(marked "(demo)") until a GN officer enters the real ones for their division.
"""

EMERGENCY_NUMBERS = [
    {"name": "Disaster Management Centre", "number": "117"},
    {"name": "Suwa Seriya ambulance", "number": "1990"},
    {"name": "Police emergency", "number": "119"},
]

SAFE_PLACES_DEMO = {
    "Badulla GN (demo)": ["School hall (demo)", "Temple premises (demo)"],
    "Nuwara Eliya GN (demo)": ["Community centre (demo)", "School hall (demo)"],
    "Kandy GN (demo)": ["Temple premises (demo)", "Community centre (demo)"],
}


def hospitals_link(lat: float, lng: float) -> str:
    return f"https://www.google.com/maps/search/hospital/@{lat},{lng},13z"


def directions_link(lat: float, lng: float) -> str:
    return f"https://www.google.com/maps/dir/?api=1&destination={lat},{lng}"


def tel_link(number: str) -> str:
    return f"tel:{number}"


def safe_places(gn: str) -> list[str]:
    return SAFE_PLACES_DEMO.get(gn, ["School hall (demo)", "Community centre (demo)"])
