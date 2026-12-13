"""Shared helpers: list showtimes, read a seat map, score it, hold seats, notify."""
import os, re, urllib.request
from urllib.parse import urljoin

from urllib.parse import urlsplit as _us
_u = _us(os.environ.get("MOVIE_URL", ""))
BASE = f"{_u.scheme}://{_u.netloc}"
N_SEATS = int(os.environ.get("SEATS", "3"))
BAND = float(os.environ.get("CENTER_BAND", "0.5"))
CINEMA = os.environ.get("CINEMA", "Almaza")
EXPERIENCE = os.environ.get("EXPERIENCE", "IMAX")  # "" = any experience
# AFTER="YYYY-MM-DD" or "YYYY-MM-DD HH:MM" (24h): only showtimes starting at/after this moment
_AFTER = (os.environ.get("AFTER") or os.environ.get("AFTER_DATE") or "").strip()
AFTER_DATE = _AFTER[:10].replace("-", "")
AFTER_HM = _AFTER[11:16] if len(_AFTER) > 10 else "00:00"


def _hm(t):
    """'11:00pm' -> '23:00'"""
    m = re.match(r"(\d{1,2}):(\d{2})\s*([ap]m)?", t.strip().lower())
    if not m:
        return "00:00"
    h, mi, ap = int(m.group(1)), m.group(2), m.group(3)
    if ap == "pm" and h != 12: h += 12
    if ap == "am" and h == 12: h = 0
    return f"{h:02d}:{mi}"
BAD = re.compile(r"sold|allocated|disabled|noinput|special|blank", re.I)
GUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def launch(p):
    args = ["--disable-blink-features=AutomationControlled"]
    if os.environ.get("HIDE", "1") == "1":  # real Chrome, just placed off-screen
        args += ["--window-position=-32000,-32000", "--window-size=1400,1000"]
    return p.chromium.launch(headless=False, channel=os.environ.get("BROWSER", "msedge"), args=args)


def notify(title, msg, link=None, actions=None, topic=None):
    topic = topic or os.environ.get("NTFY_TOPIC") or open(os.path.join(os.environ.get("APP_DIR") or os.path.dirname(os.path.abspath(__file__)), "ntfy_topic.txt")).read().strip()
    h = {"Title": title.encode("ascii", "ignore").decode(), "Priority": "urgent", "Tags": "movie_camera"}
    if link:
        h["Click"] = link
    if actions:
        h["Actions"] = "; ".join(actions)
    req = urllib.request.Request("https://ntfy.sh/" + topic, data=msg.encode(), method="POST", headers=h)
    try:
        urllib.request.urlopen(req, timeout=15)
    except Exception as e:
        print("notify failed:", e)


def _dismiss(pg):
    pg.evaluate("() => document.querySelectorAll('.cc-window').forEach(e => e.remove())")
    ag = pg.locator("a[data-dismiss=true]", has_text="I Agree")
    for _ in range(3):
        if ag.count() and ag.first.is_visible():
            ag.first.click(); pg.wait_for_timeout(1500); return
        pg.wait_for_timeout(1000)


def list_showtimes(pg, movie_url):
    """All showtimes at CINEMA across every date tab: [{date, label, time, experience, url}]."""
    r = pg.goto(movie_url, timeout=90000, wait_until="domcontentloaded"); pg.wait_for_timeout(6000)
    import sys as _s
    print("DEBUG status", r.status if r else None, "title:", pg.title(), file=_s.stderr)
    dates = pg.evaluate("""() => [...document.querySelectorAll('a[href*="?d="]')]
        .map(a => ({href: a.getAttribute('href'), label: a.innerText.trim()}))""")
    seen, tabs = set(), [{"href": movie_url, "label": "Today"}]
    for d in dates:
        if d["href"] not in seen:
            seen.add(d["href"]); tabs.append(d)
    out = []
    import datetime
    today = datetime.date.today().strftime("%Y%m%d")
    for t in tabs:
        url = urljoin(BASE, t["href"])
        tab_date = (re.search(r"[?&]d=(\d{8})", url) or [None, today])[1]
        if AFTER_DATE and tab_date < AFTER_DATE:
            continue
        if url != pg.url:
            pg.goto(url, timeout=90000, wait_until="domcontentloaded"); pg.wait_for_timeout(5000)
        m = re.search(r"[?&]d=(\d{8})", url)
        rows = pg.evaluate("""() => [...document.querySelectorAll('h3.highlight')].flatMap(h => {
            const ol = h.nextElementSibling; if (!ol) return [];
            return [...ol.querySelectorAll(':scope > li')].flatMap(li => {
              const exp = (li.querySelector('strong') || {}).innerText || '';
              return [...li.querySelectorAll('a.showtime')].map(a => ({cinema: h.innerText.trim(),
                  experience: exp.trim(), time: a.innerText.trim(), url: a.href})); }); })""")
        for r in rows:
            if CINEMA.lower() in r["cinema"].lower() and EXPERIENCE.lower() in r["experience"].lower():
                r["date"] = m.group(1) if m else today; r["label"] = t["label"]
                out.append(r)
    if AFTER_DATE:
        out = [r for r in out if (r["date"], _hm(r["time"])) >= (AFTER_DATE, AFTER_HM)]
    uniq = {r["url"]: r for r in out}
    return list(uniq.values())


def open_seat_map(pg, showtime_url):
    pg.goto(showtime_url, timeout=90000, wait_until="domcontentloaded"); pg.wait_for_timeout(5000)
    g = pg.locator('a[href*="/seats/fetch"]')
    if g.count():
        pg.goto(urljoin(BASE, g.first.get_attribute("href")), wait_until="domcontentloaded")
        pg.wait_for_timeout(6000)
    try:
        pg.locator("a[data-dismiss=true]", has_text="I Agree").first.wait_for(state="visible", timeout=10000)
    except Exception:
        pass
    _dismiss(pg)


def read_seats(pg):
    seats = pg.evaluate("""() => [...document.querySelectorAll('td.seat')]
      .filter(td => !/blank/.test(td.className))
      .map(td => { const r = td.getBoundingClientRect(); const inp = td.querySelector('input[name=seat]');
        return {cls: td.className + (inp && inp.disabled ? ' disabled' : '') + (inp ? '' : ' noinput'),
                txt: inp ? inp.dataset.label : '', id: inp ? inp.id : '',
                x: r.x + r.width/2, y: r.y + r.height/2, w: r.width}; })""")
    scr = pg.evaluate("""() => { const e = document.querySelector('.seating-plan .screen');
        if (!e) return null; const r = e.getBoundingClientRect(); return r.y + r.height/2; }""")
    return seats, scr


def best_block(seats, scr, n=N_SEATS):
    """Returns (score, block). score = (row_rank_from_screen, center_offset_fraction). Lower is better."""
    if not seats:
        return None
    xs = [s["x"] for s in seats]; left, right = min(xs), max(xs)
    width = max(right - left, 1)
    center, half = (left + right) / 2, width * BAND / 2
    row_ys = sorted({round(s["y"] / 8) for s in seats},
                    key=lambda ry: abs(ry * 8 - scr) if scr is not None else ry)
    rank = {ry: i for i, ry in enumerate(row_ys)}
    pitch = sorted(s["w"] for s in seats)[len(seats) // 2] * 1.6
    rows = {}
    for s in seats:
        if not BAD.search(s["cls"]):
            rows.setdefault(round(s["y"] / 8), []).append(s)
    best = None
    for ry, row in rows.items():
        row.sort(key=lambda s: s["x"])
        for k in range(len(row) - n + 1):
            blk = row[k:k + n]
            if any(blk[j + 1]["x"] - blk[j]["x"] > pitch for j in range(n - 1)):
                continue
            if any(abs(s["x"] - center) > half for s in blk):
                continue
            off = abs(sum(s["x"] for s in blk) / n - center) / width
            score = (rank[ry], round(off, 3))
            if best is None or score < best[0]:
                best = (score, blk)
    return best


def abandon(pg):
    a = pg.locator('a[href*="/abandon"]')
    if a.count():
        try:
            pg.goto(urljoin(BASE, a.first.get_attribute("href")), wait_until="domcontentloaded", timeout=30000)
        except Exception:
            pass


def hold(pg, showtime_url, out_dir=None):
    """Select the best block and confirm. Returns (url, guid, seat labels) or None."""
    open_seat_map(pg, showtime_url)
    seats, scr = read_seats(pg)
    best = best_block(seats, scr)
    if not best:
        return None
    for s in best[1]:
        _dismiss(pg); pg.locator("label:has(#%s)" % s["id"]).click(); pg.wait_for_timeout(700)
    _dismiss(pg)
    pg.get_by_role("button", name="Confirm Seats").first.click(timeout=15000)
    pg.wait_for_timeout(8000)
    if out_dir:
        pg.screenshot(path=os.path.join(out_dir, "held.png"), full_page=True)
    m = GUID_RE.search(pg.url)
    return pg.url, (m.group(0) if m else None), [s["txt"] for s in best[1]]


STILL = re.compile(r"still (here|there)|yes|continue|i.?m here", re.I)


def keep_alive(pg):
    """Look active so the site's inactivity check doesn't expire the hold. Returns False once expired."""
    try:
        txt = pg.content().lower()
        if "has expired" in txt or "booking has expired" in txt:
            return False
        import random
        pg.mouse.move(300 + random.randint(0, 400), 300 + random.randint(0, 300))
        pg.mouse.wheel(0, random.choice([-40, 40]))
        if "still there" in txt or "still here" in txt:
            for loc in (pg.get_by_role("button", name=STILL), pg.get_by_role("link", name=STILL)):
                if loc.count() and loc.first.is_visible():
                    loc.first.click(); print("answered 'still there' prompt"); break
    except Exception as e:
        print("keep_alive:", e)
    return True
