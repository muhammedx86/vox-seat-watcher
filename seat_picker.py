"""Pick the best Premium seats at VOX City Centre Almaza.

Rules (from user):
  - Premium seats only
  - As close to the screen as possible
  - Centered; never the left/right sides
"""

# --- preferences -----------------------------------------------------------
CINEMA = "Almaza"          # matched against the VOX cinema name
SEAT_TYPE = "premium"      # matched against seat category / class (case-insensitive)
SEATS_NEEDED = 3           # how many seats together (adjacent, same row)
CENTER_BAND = 0.5          # only the middle 50% of the row's width is allowed


def pick_seats(seats, n=SEATS_NEEDED):
    """seats: list of dicts {row, col, x, available, category}
         row: row label; col: seat label; x: horizontal position (px or index);
         row_order: 0 = row nearest the screen (filled in by the scraper).
    Returns the best block of n adjacent seats, or None."""
    prem = [s for s in seats if s["available"] and SEAT_TYPE in s["category"].lower()]
    if not prem:
        return None

    # horizontal extent of the whole auditorium -> screen center
    xs = [s["x"] for s in seats]
    left, right = min(xs), max(xs)
    center = (left + right) / 2
    half_band = (right - left) * CENTER_BAND / 2

    rows = {}
    for s in prem:
        rows.setdefault(s["row_order"], []).append(s)

    best, best_score = None, None
    for order, row in rows.items():
        row.sort(key=lambda s: s["x"])
        for i in range(len(row) - n + 1):
            block = row[i:i + n]
            # must be truly adjacent (no gap / aisle between them)
            if n > 1 and any(block[j + 1]["seat_index"] - block[j]["seat_index"] != 1
                             for j in range(n - 1)):
                continue
            mid = sum(s["x"] for s in block) / n
            off = abs(mid - center)
            if any(abs(s["x"] - center) > half_band for s in block):
                continue  # touches the sides -> rejected
            # front-most row wins; ties broken by closeness to center
            score = (order, off)
            if best_score is None or score < best_score:
                best, best_score = block, score
    return best
