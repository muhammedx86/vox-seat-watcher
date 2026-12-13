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
    for section in cp.sections():
        for k, v in cp[section].items():
            os.environ.setdefault(k.upper(), v.strip().strip('"'))


def main():
    load_settings()
    mode = sys.argv[1] if len(sys.argv) > 1 else "watch"
    log = os.path.join(APP_DIR, "dates.log" if mode == "dates" else "watch.log")
    with open(log, "a", encoding="utf-8", buffering=1) as fh:
        sys.stdout = sys.stderr = fh
        print("====", datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), mode)
        try:
            if mode == "dates":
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
