"""Generate the SYNTHETIC transport dataset used by the P38 Journey Helper.

All stops, route IDs, timings and fares are SIMULATED demonstration data.
They are loosely inspired by Bengaluru place names but are NOT official
BMTC / Namma Metro information.

Run:  python data/generate_dataset.py
Output (in data/): stops.csv, routes.csv, route_stops.csv, trips.csv

The generator is deterministic (no randomness) so every run produces the
same files -> reproducible tests and evidence.
"""
from __future__ import annotations

import csv
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent

# stop_id, display name, aliases (lower-case, '|' separated)
STOPS = [
    ("MAJ", "Majestic", "majestic|kempegowda bus station|kbs|kempegowda|city bus stand"),
    ("LAL", "Lalbagh", "lalbagh|lal bagh"),
    ("JAY", "Jayanagar", "jayanagar|jaya nagar"),
    ("BTM", "BTM Layout", "btm layout|btm"),
    ("SLK", "Silk Board", "silk board|silkboard|central silk board"),
    ("BOM", "Bommanahalli", "bommanahalli"),
    ("ECY", "Electronic City", "electronic city|electronics city|ecity|e city|e-city"),
    ("MGR", "MG Road", "mg road|m g road|mahatma gandhi road"),
    ("IND", "Indiranagar", "indiranagar|indira nagar"),
    ("MAR", "Marathahalli", "marathahalli|marthahalli"),
    ("WHF", "Whitefield", "whitefield|white field|itpl"),
    ("HEB", "Hebbal", "hebbal"),
    ("AIR", "Airport", "airport|kia|kempegowda airport|kempegowda international airport"),
    ("HSR", "HSR Layout", "hsr layout|hsr"),
    ("KRP", "KR Puram", "kr puram|k r puram|krishnarajapuram"),
    ("BSK", "Banashankari", "banashankari"),
    ("KOR", "Koramangala", "koramangala"),
    ("YPR", "Yeshwanthpur", "yeshwanthpur|yeshwantpur|yesvantpur"),
    ("HOS", "Hosa Road", "hosa road|hosa road bangalore"),
    ("BOM2", "Bommasandra", "bommasandra|bommasandra bangalore"),
]

# route_id, name, mode, fare_base, fare_per_stop, first_dep, last_dep, headway_min,
# [(stop_id, minutes_from_start), ...]  (outbound direction)
ROUTES = [
    ("B101", "Majestic - Electronic City (via Jayanagar)", "bus", 10, 4, "05:30", "22:00", 20,
     [("MAJ", 0), ("LAL", 12), ("JAY", 22), ("BTM", 32), ("SLK", 40), ("BOM", 50), ("ECY", 65)]),
    ("B102", "Majestic - Whitefield (via MG Road)", "bus", 10, 5, "05:45", "22:15", 15,
     [("MAJ", 0), ("MGR", 15), ("IND", 28), ("MAR", 50), ("WHF", 70)]),
    ("B103", "Majestic - Airport Express", "bus", 50, 30, "05:00", "22:30", 30,
     [("MAJ", 0), ("HEB", 30), ("AIR", 75)]),
    ("B104", "Silk Board - KR Puram (Outer Ring Road)", "bus", 10, 5, "06:00", "21:30", 20,
     [("SLK", 0), ("HSR", 10), ("MAR", 35), ("KRP", 55)]),
    ("B105", "Banashankari - Electronic City (via Koramangala)", "bus", 10, 4, "06:00", "21:00", 30,
     [("BSK", 0), ("JAY", 12), ("KOR", 30), ("SLK", 42), ("ECY", 70)]),
    ("B106", "Yeshwanthpur - HSR Layout (via Majestic)", "bus", 10, 4, "06:15", "21:45", 25,
     [("YPR", 0), ("MAJ", 20), ("KOR", 45), ("HSR", 60)]),
    ("M1", "Metro Purple Line (simulated)", "metro", 10, 6, "05:00", "23:00", 10,
     [("MAJ", 0), ("MGR", 6), ("IND", 12), ("KRP", 22), ("WHF", 34)]),
    ("M2", "Metro Green Line (simulated)", "metro", 10, 6, "05:00", "23:00", 10,
     [("YPR", 0), ("MAJ", 10), ("JAY", 20), ("BSK", 26)]),
    ("M3", "Metro Yellow Line (simulated)", "metro", 10, 7, "05:30", "22:30", 12,
     [("JAY", 0), ("BTM", 5), ("SLK", 10), ("ECY", 28)]),
    ("B107", "Hosa Road - Bommasandra via Electronic City", "bus", 10, 5, "06:00", "21:00", 20,
     [("HOS", 0), ("ECY", 20), ("BOM2", 45)]),
]


def _to_min(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _to_hhmm(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def build() -> dict[str, int]:
    stops_rows = [{"stop_id": s, "stop_name": n, "aliases": a} for s, n, a in STOPS]
    routes_rows, rs_rows, trip_rows = [], [], []

    for rid, name, mode, base, per_stop, first, last, headway, stops in ROUTES:
        total = stops[-1][1]
        directions = {
            "O": stops,
            # inbound: reverse order, offsets re-based so first stop = 0
            "I": [(sid, total - off) for sid, off in reversed(stops)],
        }
        for d, seq in directions.items():
            variant = f"{rid}-{d}"
            routes_rows.append({
                "route_id": variant,
                "route_short": rid,
                "route_name": name,
                "direction": "outbound" if d == "O" else "inbound",
                "mode": mode,
                "fare_base": base,
                "fare_per_stop": per_stop,
                "first_dep": first,
                "last_dep": last,
                "headway_min": headway,
            })
            for seq_no, (sid, off) in enumerate(seq):
                rs_rows.append({"route_id": variant, "stop_seq": seq_no,
                                "stop_id": sid, "offset_min": off})
            t, n = _to_min(first), 1
            while t <= _to_min(last):
                trip_rows.append({"trip_id": f"{variant}-{n:03d}", "route_id": variant,
                                  "start_time": _to_hhmm(t)})
                t += headway
                n += 1

    files = {
        "stops.csv": stops_rows, "routes.csv": routes_rows,
        "route_stops.csv": rs_rows, "trips.csv": trip_rows,
    }
    for fname, rows in files.items():
        with open(DATA_DIR / fname, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    return {k: len(v) for k, v in files.items()}


if __name__ == "__main__":
    counts = build()
    for k, v in counts.items():
        print(f"{k}: {v} rows")
    print("NOTE: all data is SIMULATED demonstration data.")
