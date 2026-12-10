"""GeoCrack - the demo spots everyone shares (owner: Haritha).

Imara's Report page uses this list for the "choose your spot" dropdown, and
alerts.py / followups.py use it to know which GN division a spot belongs to.
Edit names and coordinates here only, so all files stay in step.
"""

SPOTS = {
    "badulla-01": {
        "place": "Mahawattagama, Hali-Ela (demo spot 1)",
        "gn_division": "Mahawattagama",
        "district": "Badulla", "ds": "Hali-Ela",
        "lat": 6.98, "lng": 81.05,
    },
    "nuwaraeliya-01": {
        "place": "Nuwara Eliya Central (demo spot 2)",
        "gn_division": "Nuwara Eliya Central",
        "district": "Nuwara Eliya", "ds": "Nuwara Eliya",
        "lat": 6.97, "lng": 80.78,
    },
    "kandy-01": {
        "place": "Katukele, Kandy (demo spot 3)",
        "gn_division": "Katukele",
        "district": "Kandy", "ds": "Gangawata Korale",
        "lat": 7.29, "lng": 80.63,
    },
}


def get_spot(spot_id: str) -> dict:
    """Spot details, or a safe default for an unknown spot."""
    return SPOTS.get(spot_id, {"place": spot_id, "gn_division": "Unknown GN",
                               "lat": None, "lng": None})