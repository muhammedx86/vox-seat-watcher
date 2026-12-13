"""Rank every showtime of a movie at CINEMA by its best block of seats.

  python scan.py list  MOVIE_URL                -> prints showtimes JSON
  python scan.py score SHOWTIME_URL [meta.json] -> prints one scored result JSON
  python scan.py all   MOVIE_URL [--hold-best]  -> list + score all + notify top results
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
import vox

TOP = 3


def score_one(pg, st):
    vox.open_seat_map(pg, st["url"])
    seats, scr = vox.read_seats(pg)
    best = vox.best_block(seats, scr)
    vox.abandon(pg)  # release the empty session; nothing was selected
    res = dict(st)
    if best:
        res.update(row_rank=best[0][0], offset=best[0][1], seats=[s["txt"] for s in best[1]],
                   free=sum(1 for s in seats if not vox.BAD.search(s["cls"])))
    else:
        res.update(row_rank=None, seats=None)
    return res


def report(results, held=None):
    ok = sorted([r for r in results if r.get("seats")], key=lambda r: (r["row_rank"], r["offset"]))
    for r in ok:
        print(f'{r["label"]:>12} {r["time"]:>8} {r["experience"][:20]:20} row#{r["row_rank"] + 1} '
              f'{",".join(r["seats"])}  {r["url"]}')
    if not ok:
        print("no showtime has a suitable block"); return ok
    top = ok[:TOP]
    lines = [f'{i + 1}. {r["label"]} {r["time"]} ({r["experience"] or "?"}) - row {r["row_rank"] + 1} from screen: '
             f'{", ".join(r["seats"])}' for i, r in enumerate(top)]
    actions = [f'view, #{i + 1} {r["label"]} {r["time"]}, {r["url"]}' for i, r in enumerate(top)]
    title = f"Best seats: {len(ok)} showtimes checked"
    if held:
        title = "HELD " + ", ".join(held[2]) + " - tap to pay"
        lines.insert(0, "Held #1 (timer ~6 min): " + held[0])
        actions.insert(0, f"view, Open held booking, {held[0]}")
    vox.notify(title, "\n".join(lines), link=held[0] if held else top[0]["url"], actions=actions[:3])
    return ok


def main():
    mode, arg = sys.argv[1], sys.argv[2]
    with sync_playwright() as p:
        b = vox.launch(p)
        pg = b.new_page(viewport={"width": 1400, "height": 1000})
        if mode == "list":
            print(json.dumps(vox.list_showtimes(pg, arg)))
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
                        held = vox.hold(pg, r["url"])
                    except Exception as e:
                        print("hold failed", r["url"], e)
                    if held:
                        break
            report(results, held)
            if held:
                for _ in range(80):
                    pg.wait_for_timeout(5000)
                    if "expired" in pg.content().lower():
                        break
        elif mode == "all":
            shows = vox.list_showtimes(pg, arg)
            print(len(shows), "showtimes at", vox.CINEMA)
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
            held = None
            ok = sorted([r for r in results if r.get("seats")], key=lambda r: (r["row_rank"], r["offset"]))
            if "--hold-best" in sys.argv and ok:
                held = vox.hold(pg, ok[0]["url"])
            report(results, held)
            if held:  # keep the session alive until the hold expires
                for _ in range(80):
                    pg.wait_for_timeout(5000)
                    if "expired" in pg.content().lower():
                        break
        b.close()


if __name__ == "__main__":
    main()
