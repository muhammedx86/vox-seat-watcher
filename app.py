"""VOXWatcher entry point.

  VOXWatcher.exe watch   -> seat watcher (scan, hold best, alert)
  VOXWatcher.exe dates   -> date watcher (alert on newly added dates)
Reads settings.ini next to the exe; state files and logs live there too.
"""
import configparser, datetime, os, sys, traceback

APP_DIR = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
os.environ["APP_DIR"] = APP_DIR
os.chdir(APP_DIR)


def load_settings():
    cp = configparser.ConfigParser(interpolation=None)
    cp.optionxform = str  # keep KEY case
    cp.read(os.path.join(APP_DIR, "settings.ini"), encoding="utf-8")
    keep_empty = {"EXPERIENCE", "AFTER", "DATES_MOVIE_URL"}  # empty has a meaning for these
    for section in cp.sections():
        for k, v in cp[section].items():
            k, v = k.upper(), v.strip().strip('"')
            if v or k in keep_empty:
                os.environ.setdefault(k, v)
    os.environ.setdefault("MOVIE_URL", "https://egy.voxcinemas.com/movies/dune-part-three")
    ensure_topics()


def ensure_topics():
    """Create a random private topic for any empty NTFY_* value and save it into settings.ini."""
    import re, secrets
    ini = os.path.join(APP_DIR, "settings.ini")
    text = open(ini, encoding="utf-8").read() if os.path.exists(ini) else ""
    changed = False
    for key, prefix in (("NTFY_TOPIC", "vox-seats-"), ("NTFY_DATES_TOPIC", "vox-dates-")):
        if os.environ.get(key):
            continue
        val = prefix + secrets.token_hex(6)
        os.environ[key] = val
        new, n = re.subn(r"(?m)^(\s*%s\s*=).*$" % key, r"\g<1> " + val, text)
        text = new if n else text + "\n%s = %s\n" % (key, val)
        changed = True
    if changed:
        open(ini, "w", encoding="utf-8").write(text)


def hello():
    """Check VOX access and send a 'connected' alert to both topics."""
    import platform
    from playwright.sync_api import sync_playwright
    import vox
    status = "unknown"
    try:
        with sync_playwright() as p:
            b = vox.launch(p); pg = b.new_page()
            r = pg.goto(os.environ["MOVIE_URL"], timeout=90000, wait_until="domcontentloaded")
            status = f"{r.status if r else '?'} - {pg.title()[:60]}"
            ok = bool(r and r.status == 200)
            b.close()
    except Exception as e:
        ok, status = False, f"error: {e}"[:120]
    pc = platform.node()
    head = ("\u2705 VOX Watcher connected on " if ok else "\u26a0\ufe0f VOX Watcher on ") + pc + ("" if ok else " CANNOT reach VOX")
    body = (f"VOX page: {status}\n"
            f"Movie: {os.environ['MOVIE_URL']}\n"
            f"Cinema: {os.environ.get('CINEMA', 'Almaza')} | Format: {os.environ.get('EXPERIENCE', 'IMAX') or 'any'} | "
            f"Seats: {os.environ.get('SEATS', '3')} | After: {os.environ.get('AFTER') or 'all'}")
    vox.notify(head + " (seat alerts)", body, link=os.environ["MOVIE_URL"], topic=os.environ["NTFY_TOPIC"])
    vox.notify(head + " (date alerts)", body, link=os.environ["MOVIE_URL"], topic=os.environ["NTFY_DATES_TOPIC"])
    with open(os.path.join(APP_DIR, "TOPICS.txt"), "w", encoding="utf-8") as fh:
        fh.write("Subscribe to these in the ntfy app:\n"
                 f"  Seat holds & rankings: {os.environ['NTFY_TOPIC']}\n"
                 f"  New dates:             {os.environ['NTFY_DATES_TOPIC']}\n"
                 f"Last check: VOX page {status}\n")
    print(head, "|", status)


def main():
    load_settings()
    mode = sys.argv[1] if len(sys.argv) > 1 else "watch"
    log = os.path.join(APP_DIR, {"dates": "dates.log", "hello": "hello.log"}.get(mode, "watch.log"))
    with open(log, "a", encoding="utf-8", buffering=1) as fh:
        sys.stdout = sys.stderr = fh
        print("====", datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), mode)
        try:
            if mode == "hello":
                hello()
            elif mode == "dates":
                import dates
                sys.argv = ["dates", os.environ.get("DATES_MOVIE_URL") or os.environ["MOVIE_URL"]]
                dates.main()
            else:
                import scan
                sys.argv = ["scan", "all", os.environ["MOVIE_URL"], "--seen", os.path.join(APP_DIR, "seen.json")]
                if os.environ.get("HOLD", "true").lower() == "true":
                    sys.argv.append("--hold-best")
                scan.main()
        except SystemExit:
            pass
        except Exception:
            traceback.print_exc()


if __name__ == "__main__":
    main()
