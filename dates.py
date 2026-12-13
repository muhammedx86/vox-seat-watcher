"""Watch the date bar of a VOX movie page and alert only on newly added dates.

  python dates.py MOVIE_URL     (state: seen_dates.json; topic: ntfy_dates_topic.txt or NTFY_DATES_TOPIC)
First run records the current dates silently (set FORCE=true to alert anyway).
"""
import datetime, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from urllib.parse import urljoin
from playwright.sync_api import sync_playwright
import vox

HERE = os.environ.get("APP_DIR") or os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "seen_dates.json")


def topic():
    return os.environ.get("NTFY_DATES_TOPIC") or open(os.path.join(HERE, "ntfy_dates_topic.txt")).read().strip()


def main():
    movie = sys.argv[1]
    with sync_playwright() as p:
        b = vox.launch(p)
        pg = b.new_page()
        r = pg.goto(movie, timeout=90000, wait_until="domcontentloaded")
        pg.wait_for_timeout(5000)
        if not r or r.status != 200:
            print("page status", r.status if r else None); b.close(); return
        tabs = pg.evaluate("""() => [...document.querySelectorAll('a[href*="?d="]')]
            .map(a => ({href: a.getAttribute('href'), label: a.innerText.trim().replace(/\\s+/g, ' ')}))""")
        b.close()
    dates = {}
    for t in tabs:
        m = re.search(r"[?&]d=(\d{8})", t["href"])
        if m:
            dates[m.group(1)] = {"label": t["label"], "url": urljoin(vox.BASE, t["href"])}
    print(len(dates), "dates:", ", ".join(v["label"] for v in dates.values()))
    first_run = not os.path.exists(STATE)
    seen = set() if first_run else set(json.load(open(STATE)))
    new = sorted(set(dates) - seen)
    json.dump(sorted(seen | set(dates)), open(STATE, "w"))
    if not new or (first_run and os.environ.get("FORCE") != "true"):
        print("no new dates" if not new else "first run: recorded %d dates" % len(new)); return
    lines = [f'{dates[d]["label"]} ({datetime.datetime.strptime(d, "%Y%m%d"):%a %d %b})' for d in new]
    actions = [f'view, {dates[d]["label"]}, {dates[d]["url"]}' for d in new[:3]]
    vox.notify(f"New VOX dates: {', '.join(dates[d]['label'] for d in new)}",
               "New dates added:\n" + "\n".join(f"- {l}: {dates[d]['url']}" for l, d in zip(lines, new)),
               link=dates[new[0]]["url"], actions=actions, topic=topic())
    print("NEW:", new)


if __name__ == "__main__":
    main()
