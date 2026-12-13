"""Rank every showtime of a movie at CINEMA by its best block of seats.

  python scan.py list  MOVIE_URL                -> prints showtimes JSON
  python scan.py score SHOWTIME_URL [meta.json] -> prints one scored result JSON
  python scan.py all   MOVIE_URL [--hold-best]  -> list + score all + notify top results
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
import core

TOP = 3


def score_one(pg, st):
    core.open_seat_map(pg, st["url"])
    seats, scr = core.read_seats(pg)
    best = core.best_block(seats, scr)
    core.abandon(pg)  # release the empty session; nothing was selected
    res = dict(st)
    if best:
        res.update(row_rank=best[0][0], offset=best[0][1], seats=[s["txt"] for s in best[1]],
                   free=sum(1 for s in seats if not core.BAD.search(s["cls"])))
    else:
        res.update(row_rank=None, seats=None)
    return res


def report(results, holds=()):
    ok = sorted([r for r in results if r.get("seats")], key=lambda r: (r["row_rank"], r["offset"]))
    for r in ok:
        print(f'{r["label"]:>12} {r["time"]:>8} {r["experience"][:20]:20} row#{r["row_rank"] + 1} '
              f'{",".join(r["seats"])}  {r["url"]}')
    if not ok:
        print("no showtime has a suitable block"); return ok
    held_urls = {r["url"] for r, _ in holds}
    rest = [r for r in ok if r["url"] not in held_urls][:TOP]
    lines, actions, link = [], [], None
    if holds:
        r, h = holds[0]
        title = f"HELD {', '.join(h[2])} - {r['label']} {r['time']} - pay by {h[3] if len(h) > 3 else '~6 min'}"
        lines.append(f"HELD: {r['label']} {r['time']} ({r['experience'] or '?'}): {', '.join(h[2])}")
        actions.append(f"view, Pay for held, {h[0]}")
        link = h[0]
    else:
        title = f"Best seats: {len(ok)} showtimes checked"
    if rest:
        lines.append("Next best (not held):")
    for i, r in enumerate(rest):
        lines.append(f'{i + 2 if holds else i + 1}. {r["label"]} {r["time"]} ({r["experience"] or "?"}) - row {r["row_rank"] + 1}: {", ".join(r["seats"])}')
        actions.append(f'view, {r["label"]} {r["time"]}, {r["url"]}')
    link = link or rest[0]["url"]
    core.notify(title, "\n".join(lines), link=link, actions=actions[:3])
    return ok


def main():
    mode, arg = sys.argv[1], sys.argv[2]
    with sync_playwright() as p:
        b = core.launch(p)
        pg = b.new_page(viewport={"width": 1400, "height": 1000})
        if mode == "list":
            print(json.dumps(core.list_showtimes(pg, arg)))
        elif mode == "score":
            meta = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {"url": arg, "label": "", "time": "", "experience": ""}
            print(json.dumps(score_one(pg, meta)))
        elif mode == "finish":
            # arg = folder of per-showtime result JSONs; argv[3] = seen.json (state)
            import glob
            results = [json.load(open(x)) for x in glob.glob(os.path.join(arg, "**", "*.json"), recursive=True)]
            seen_f = sys.argv[3] if len(sys.argv) > 3 else None
            seen = set(json.load(open(seen_f))) if seen_f and os.path.exists(seen_f) else set()
            now = {r["url"] for r in results}
            new = now - seen
            force = os.environ.get("FORCE", "") == "true"
            if seen_f:
                json.dump(sorted(seen | now), open(seen_f, "w"))
            print(len(results), "scored,", len(new), "new")
            if not (new or force):
                print("nothing new - no alert"); b.close(); return
            ok = sorted([r for r in results if r.get("seats")], key=lambda r: (r["row_rank"], r["offset"]))
            held = None
            if os.environ.get("HOLD", "true") == "true" and ok:
                for r in ok[:3]:  # fall back to next best if the seats got taken meanwhile
                    try:
                        held = core.hold(pg, r["url"])
                    except Exception as e:
                        print("hold failed", r["url"], e)
                    if held:
                        break
            report(results, [(ok[0], held)] if held else [])
            if held:
                for _ in range(80):
                    pg.wait_for_timeout(5000)
                    if "expired" in pg.content().lower():
                        break
        elif mode == "all":
            shows = core.list_showtimes(pg, arg)
            print(len(shows), "showtimes at", core.CINEMA)
            results = []
            for st in shows:
                try:
                    results.append(score_one(pg, st))
                except Exception as e:
                    print("skip", st["url"], e)
            if "--seen" in sys.argv:  # only alert/hold when new showtimes appear
                seen_f = sys.argv[sys.argv.index("--seen") + 1]
                seen = set(json.load(open(seen_f))) if os.path.exists(seen_f) else set()
                now = {r["url"] for r in results}
                json.dump(sorted(seen | now), open(seen_f, "w"))
                if not (now - seen) and os.environ.get("FORCE") != "true":
                    print("nothing new - no alert"); b.close(); return
                print(len(now - seen), "new showtimes")
            ok = sorted([r for r in results if r.get("seats")], key=lambda r: (r["row_rank"], r["offset"]))
            holds, pages = [], []
            if "--hold-best" in sys.argv:
                want = int(os.environ.get("HOLD_COUNT", "1"))
                for r in ok:
                    if len(holds) >= want:
                        break
                    ctx = b.new_context(viewport={"width": 1400, "height": 1000})  # separate session
                    hp = ctx.new_page()
                    try:
                        h = core.hold(hp, r["url"])
                    except Exception as e:
                        print("hold failed", r["url"], e); h = None
                    # close right away: the page's own 380s countdown would auto-restart (cancel) the booking
                    ctx.close()
                    if h:
                        import datetime
                        until = (datetime.datetime.now() + datetime.timedelta(seconds=370)).strftime("%H:%M")
                        h = h + (until,)
                        holds.append((r, h))
                        print("HELD", r["label"], r["time"], h[2], "pay by", until, h[0])
            report(results, holds)
        b.close()


if __name__ == "__main__":
    main()
