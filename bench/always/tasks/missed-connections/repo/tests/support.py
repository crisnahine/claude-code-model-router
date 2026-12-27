"""A small hub to test with, on 3 November at noon."""

NOW = "2026-11-03T12:00"


def train(to, departs, arrives, **more):
    return {"to": to, "departs": f"2026-11-{departs}", "arrives": f"2026-11-{arrives}", "units": 12, "kilos": 100000, "sockets": 2,
            "fast": False, "status": "planned", **more}


def box(train=None, **more):
    return {"customer": "C1", "feet": 40, "kilos": 25000, "cooled": False, "dangerous": None, "group": None, "arrival": "A1", "to": "Velmen",
            "train": train, "status": "booked" if train else "waiting", "deliver_by": None, "booked": "2026-10-28T09:12", **more}


def hub(**boxes):
    return {
        "arrivals": {"A1": {"from": "Skelling", "due": "2026-11-03T13:00", "expected": "2026-11-03T13:00", "status": "under way"},
                     "A2": {"from": "Marrick", "due": "2026-11-03T11:00", "expected": "2026-11-03T11:10", "status": "in"}},
        "trains": {"D1": train("Velmen", "03T15:15", "03T21:00"), "D2": train("Velmen", "03T19:00", "04T02:00"), "D3": train("Tirrel", "03T19:00", "03T22:00")},
        "customers": {"C1": {"name": "Tessel Flour", "class": "standard", "notices": True},
                      "C2": {"name": "Brightmoor Paints", "class": "express", "notices": False}},
        "boxes": boxes, "journal": [], "notices": []}
