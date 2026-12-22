#!/usr/bin/env python3
"""Go/No-Go stargazing check + month graphic, in one run.

Usage: ./skycheck.py [nights=7] [min_alt_deg=30]

Prints GO nights (personal 30° cutoff, sessions end at midnight) and
writes this month's Go/No-Go page as month_<mon>.png. The sky chart is
evening only (dark until 11 PM) and shows the highest targets that clear
the altitude cutoff, so you can see where to look before bed.
"""
import os, sys, subprocess, shutil

VENV = os.path.expanduser("~/.skycheck-venv")
VENV_PY = os.path.join(VENV, "bin", "python")

def ensure_venv():
    if sys.executable.startswith(VENV + os.sep) or sys.prefix == VENV:
        return
    # Rebuild stale or partial venvs (e.g. after a system Python upgrade, or if pip is missing).
    pip_ok = os.path.exists(VENV_PY) and subprocess.run(
        [VENV_PY, "-m", "pip", "--version"], capture_output=True
    ).returncode == 0
    if not pip_ok:
        shutil.rmtree(VENV, ignore_errors=True)
        subprocess.check_call([sys.executable, "-m", "venv", VENV])
    need = subprocess.run([VENV_PY, "-c", "import ephem, playwright"], capture_output=True)
    if need.returncode != 0:
        req = os.path.join(os.path.dirname(os.path.abspath(__file__)), "requirements.txt")
        pkgs = ["-r", req] if os.path.exists(req) else ["ephem", "playwright"]
        subprocess.check_call([VENV_PY, "-m", "pip", "install", "--quiet", *pkgs])
    os.execv(VENV_PY, [VENV_PY, *sys.argv])

ensure_venv()

import math, json, calendar, datetime as dt, urllib.request, urllib.error, html, time
from zoneinfo import ZoneInfo
import ephem

# --- config (edit these) ---
LAT, LON = "46.72", "-94.40"
TZ_NAME = "America/Chicago"
PLACE = "Central Minnesota"
MAX_CLOUD, MAX_WIND, MAX_GUST = 30, 10, 20
MIN_VIS_M, MIN_DEW_SPREAD_F = 5000, 3
MAX_PM25, MAX_AOD = 35, 0.4  # smoke / aerosol thresholds when data is available
CHROME = os.environ.get("SKYCHECK_CHROME", "/usr/bin/google-chrome")
# Extra models used only to flag forecast disagreement (the main forecast stays best-match).
MODELS = ["ecmwf_ifs025", "gfs_seamless", "icon_seamless"]
# ---------------------------

NIGHTS = int(sys.argv[1]) if len(sys.argv) > 1 else 7
MIN_ALT = float(sys.argv[2]) if len(sys.argv) > 2 else 30.0

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)

tz = ZoneInfo(TZ_NAME)
today = dt.datetime.now(tz).date()
Y, M = today.year, today.month
LAB = calendar.month_name[M]
nd = calendar.monthrange(Y, M)[1]

# Targets live in _data/targets.json so they can be edited without touching code.
TARGETS_FILE = os.path.normpath(os.path.join(HERE, "..", "_data", "targets.json"))
try:
    with open(TARGETS_FILE, encoding="utf-8") as f:
        _targets = json.load(f)
    T = [
        (d["name"], d["ra"], d["dec"], int(d.get("fun", 3)), bool(d.get("moon_ok", True)))
        for d in _targets
    ]
except (OSError, KeyError, TypeError, ValueError) as e:
    raise SystemExit(f"ERROR: could not load targets from {TARGETS_FILE}: {e}")

obs = ephem.Observer()
obs.lat, obs.lon, obs.elevation = LAT, LON, 400
sun, moon = ephem.Sun(), ephem.Moon()

def alt(body, t):
    obs.date = ephem.Date(t.astimezone(dt.timezone.utc).replace(tzinfo=None))
    body.compute(obs)
    return math.degrees(body.alt)

def body(ra, de):
    b = ephem.FixedBody()
    b._ra, b._dec, b._epoch = ra, de, ephem.J2000
    return b

class FetchError(RuntimeError):
    """Raised when a URL cannot be fetched after all retries."""


def fetch_json(url, tries=5, timeout=45):
    """Fetch JSON with a timeout and exponential-backoff retries.

    An early-morning run can hit a router or TLS handshake that is still waking up, so
    ride out multi-minute outages instead of failing the whole day's forecast.
    """
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as r:
                return json.load(r)
        except Exception as e:
            last = e
            if i + 1 < tries:
                delay = min(15 * 2 ** i, 120)
                print(f"weather fetch attempt {i + 1}/{tries} failed: {e}; "
                      f"retrying in {delay}s", flush=True)
                time.sleep(delay)
    raise FetchError(f"weather fetch failed after {tries} tries: {last}")

def longest_run(times, step):
    """Return (start, end) of the longest consecutive run, or None."""
    if not times:
        return None
    best = cur = [times[0]]
    for t in times[1:]:
        if t - cur[-1] == step:
            cur.append(t)
        else:
            if len(cur) > len(best):
                best = cur
            cur = [t]
    if len(cur) > len(best):
        best = cur
    return best[0], best[-1] + step

def models_disagree(w, cloud_spread=30, gust_spread=10):
    return w.get("cspread", 0) > cloud_spread or w.get("gspread", 0) > gust_spread

def effective_cloud(w):
    """Cloud that actually matters for observing.

    Low cloud is opaque and blocks the sky, mid cloud mostly does, high cirrus
    costs some contrast but is much less damaging. The total still sets a floor
    so a fully overcast high deck can't look clear just because the layers are
    split evenly.
    """
    total = w.get("cloud") or 0
    layers = ("cloud_low", "cloud_mid", "cloud_high")
    if all(w.get(k) is None for k in layers):
        return total  # no layer data: fall back to total cover
    vals = [0.6 * total]
    if w.get("cloud_low") is not None:
        vals.append(w["cloud_low"])
    if w.get("cloud_mid") is not None:
        vals.append(0.8 * w["cloud_mid"])
    if w.get("cloud_high") is not None:
        vals.append(0.4 * w["cloud_high"])
    return min(100.0, max(vals))

def smoke_level(w):
    """1.0 means at the threshold; >1 means smoke/haze is likely a problem."""
    ratios = []
    if w.get("pm25") is not None:
        ratios.append(w["pm25"] / MAX_PM25)
    if w.get("aod") is not None:
        ratios.append(w["aod"] / MAX_AOD)
    return max(ratios) if ratios else 0.0

days = min(NIGHTS + 1, 16)
url = (
    f"https://api.open-meteo.com/v1/forecast?latitude={LAT}&longitude={LON}"
    f"&hourly=cloud_cover,cloud_cover_low,cloud_cover_mid,cloud_cover_high,"
    f"wind_speed_10m,wind_gusts_10m,visibility,temperature_2m,dew_point_2m"
    f"&temperature_unit=fahrenheit&wind_speed_unit=mph&timezone={TZ_NAME}&forecast_days={days}"
)
try:
    hourly = fetch_json(url)["hourly"]
except FetchError as e:
    raise SystemExit(f"ERROR: {e}")
def hourly_at(name, i):
    """Read an optional hourly series without crashing if it is absent."""
    series = hourly.get(name)
    return series[i] if series and i < len(series) else None

wx = {}
for i, t in enumerate(hourly["time"]):
    wx[dt.datetime.fromisoformat(t).replace(tzinfo=tz)] = dict(
        cloud=hourly["cloud_cover"][i],
        cloud_low=hourly_at("cloud_cover_low", i),
        cloud_mid=hourly_at("cloud_cover_mid", i),
        cloud_high=hourly_at("cloud_cover_high", i),
        wind=hourly["wind_speed_10m"][i],
        gust=hourly["wind_gusts_10m"][i],
        vis=hourly["visibility"][i],
        temp=hourly["temperature_2m"][i],
        dew=hourly["dew_point_2m"][i],
        pm25=None,
        aod=None,
        cspread=0.0,
        gspread=0.0,
    )

# Optional cross-model spread: keeps the best-match forecast, but flags nights
# where the big models disagree so the calendar doesn't look falsely certain.
try:
    murl = (
        f"https://api.open-meteo.com/v1/forecast?latitude={LAT}&longitude={LON}"
        f"&hourly=cloud_cover,wind_speed_10m,wind_gusts_10m&models={','.join(MODELS)}"
        f"&wind_speed_unit=mph&timezone={TZ_NAME}&forecast_days={days}"
    )
    mh = fetch_json(murl, tries=2, timeout=20)["hourly"]
    models = [m for m in MODELS if f"cloud_cover_{m}" in mh]
    if len(models) > 1:
        def spread(series):
            vals = [v for v in series if v is not None]
            return (max(vals) - min(vals)) if vals else 0.0
        for i, t in enumerate(mh["time"]):
            key = dt.datetime.fromisoformat(t).replace(tzinfo=tz)
            if key not in wx:
                continue
            cs = [mh[f"cloud_cover_{m}"][i] for m in models]
            gs = [mh[f"wind_gusts_10m_{m}"][i] for m in models]
            wx[key]["cspread"] = spread(cs)
            wx[key]["gspread"] = spread(gs)
except Exception as e:
    print(f"note: multi-model confidence unavailable ({e})", file=sys.stderr)

# Optional smoke/haze data. The air-quality endpoint only forecasts 7 days and
# can return nulls at the end of that range; missing values simply mean "no
# smoke signal" rather than a failed forecast.
try:
    aurl = (
        f"https://air-quality-api.open-meteo.com/v1/air-quality?latitude={LAT}&longitude={LON}"
        f"&hourly=pm2_5,aerosol_optical_depth&timezone={TZ_NAME}"
        f"&forecast_days={min(days, 7)}"
    )
    ah = fetch_json(aurl, tries=2, timeout=20)["hourly"]
    pm = ah.get("pm2_5", [])
    aod = ah.get("aerosol_optical_depth", [])
    for i, t in enumerate(ah["time"]):
        key = dt.datetime.fromisoformat(t).replace(tzinfo=tz)
        if key in wx:
            wx[key]["pm25"] = pm[i] if i < len(pm) else None
            wx[key]["aod"] = aod[i] if i < len(aod) else None
except Exception as e:
    print(f"note: smoke/haze data unavailable ({e})", file=sys.stderr)

for _w in wx.values():
    _w["eff"] = round(effective_cloud(_w))
    _w["smoke"] = smoke_level(_w) >= 1

# --- text GO/No-Go check (30° cutoff, before midnight) ---
now = dt.datetime.now(tz)
start = now.replace(hour=12, minute=0, second=0, microsecond=0)
if now.hour < 6:
    start -= dt.timedelta(days=1)
step = dt.timedelta(minutes=10)
bodies = [(n, body(ra, de), f, mo) for n, ra, de, f, mo in T]
results = []
night_log = []
for d in range(NIGHTS):
    n0 = start + dt.timedelta(days=d)
    dark, t = [], n0
    while t < n0 + dt.timedelta(hours=20):
        if t >= now - step and alt(sun, t) < -18:
            dark.append(t)
        t += step
    if not dark:
        continue
    mid = dark[len(dark) // 2]
    obs.date = ephem.Date(mid.astimezone(dt.timezone.utc).replace(tzinfo=None))
    moon.compute(obs)
    illum = moon.moon_phase * 100
    session_end = n0 + dt.timedelta(hours=12)  # sessions end at midnight
    good, moonfree, hrs, lows = [], [], [], []
    for t in dark:
        if t >= session_end:
            break
        w = wx.get(t.replace(minute=0))
        if not w:
            continue
        hrs.append(w)
        lows.append(w["temp"])
        ok = (
            w["eff"] <= MAX_CLOUD
            and w["wind"] < MAX_WIND
            and w["gust"] < MAX_GUST
            and (w["vis"] or 0) >= MIN_VIS_M
            and (w["temp"] - w["dew"]) >= MIN_DEW_SPREAD_F
            and not w["smoke"]
        )
        if ok:
            good.append(t)
            if alt(moon, t) < 0 or illum < 25:
                moonfree.append(t)
    if not hrs:
        continue
    gh = len(good) * step.seconds / 3600
    rating = "GO" if gh >= 3 else ("MAYBE" if gh >= 1 else "NO")
    conf = "" if d < 3 else " (low confidence)"
    if any(models_disagree(w) for w in hrs):
        conf += " (models disagree)"
    night_log.append(dict(
        date=n0.strftime("%Y-%m-%d"), rating=rating,
        good_hours=round(gh, 1), low_f=round(min(lows)), note=conf.strip(),
        smoke=any(w["smoke"] for w in hrs),
        evening=[dict(time=t.strftime("%H:%M"), cloud=w["cloud"], effective_cloud=w["eff"],
                      cloud_low=w["cloud_low"], cloud_mid=w["cloud_mid"], cloud_high=w["cloud_high"],
                      wind=w["wind"], gust=w["gust"],
                      pm25=w["pm25"], aod=w["aod"], smoke=w["smoke"],
                      cloud_spread=w["cspread"], gust_spread=w["gspread"])
                 for t, w in sorted(wx.items()) if t.date() == n0.date() and 18 <= t.hour <= 23],
    ))
    if rating == "GO":
        results.append((n0, conf, good, set(moonfree), min(lows), longest_run(good, step)))

fmt = lambda t: t.strftime("%-I:%M %p").lower()
print(f"Go / No-Go · {LAB} · {PLACE}")
print(f"Clear ≤{MAX_CLOUD}% weighted cloud, wind <{MAX_WIND} mph, gusts <{MAX_GUST}, no smoke. Targets above {MIN_ALT:.0f}° before midnight.")
print("Cloud is weighted toward low/mid layers; high cirrus counts less. Smoke uses PM2.5/AOD when available.")
print("Session check uses dark hours before midnight; the calendar uses 6–11 PM averages.")
print()
if not results:
    print("No GO nights in the forecast.")
else:
    for n0, conf, good, mfree, low, win in results:
        picks = []
        for name, b, fun, moonok in bodies:
            up = [
                t
                for t in good
                if t < n0 + dt.timedelta(hours=12)
                and alt(b, t) >= MIN_ALT
                and (moonok or t in mfree)
            ]
            if up:
                peak = max(up, key=lambda t: alt(b, t))
                picks.append((fun, len(up), name, up[0], up[-1] + step, alt(b, peak), moonok))
        picks.sort(key=lambda p: (-p[0], -p[1]))
        if not picks:
            print(f"GO {n0:%a %b %-d}{conf}: (no targets above cutoff)")
            continue
        name, a, z = picks[0][2], picks[0][3], picks[0][4]
        rec = next(r for r in night_log if r["date"] == n0.strftime("%Y-%m-%d"))
        rec.update(best_target=name, window_start=fmt(win[0]), window_end=fmt(win[1]))
        window = f"longest {fmt(win[0])}-{fmt(win[1])}, " if win else ""
        print(
            f"GO {n0:%a %b %-d}{conf}: {name}, {fmt(a)}-{fmt(z)} "
            f"(clear {len(good) * step.seconds / 3600:.1f}h, {window}low {low:.0f}F)"
        )

# --- save a small history record for later forecast-vs-actual checks ---
try:
    hist_dir = os.path.join(os.path.dirname(__file__), "history")
    os.makedirs(hist_dir, exist_ok=True)
    with open(os.path.join(hist_dir, f"{today.isoformat()}.json"), "w") as f:
        json.dump(dict(
            generated=dt.datetime.now(tz).isoformat(timespec="seconds"),
            place=PLACE, forecast_days=days, models=MODELS,
            settings=dict(max_cloud=MAX_CLOUD, max_wind=MAX_WIND, max_gust=MAX_GUST,
                          min_visibility_m=MIN_VIS_M, min_dew_spread_f=MIN_DEW_SPREAD_F,
                          max_pm25=MAX_PM25, max_aod=MAX_AOD),
            nights=night_log,
        ), f, indent=2)
except Exception as e:
    print(f"note: could not save history ({e})", file=sys.stderr)

def icon(name):
    """Inline SVG, drawn heavy so it still reads at calendar-cell size.

    The screenshot renderer has no color-emoji font, and a 2px stroke in a
    24px icon collapses to a speck once it is scaled to 22px.
    """
    shapes = {
        "cloud": '<path d="M7.4 17.4h9.4a3.6 3.6 0 0 0 .2-7.2 5.1 5.1 0 0 0-9.8 1.6 3.2 3.2 0 0 0 .2 5.6z"/>',
        "wind": (
            '<path d="M3 8c2.4 0 3.4-2.8 6-2.8S12.6 8 15.2 8 18.4 5.2 21 5.2"/>'
            '<path d="M3 15.4c2.4 0 3.4-2.8 6-2.8s3.6 2.8 6.2 2.8S18.2 12.6 21 12.6"/>'
        ),
        "haze": (
            '<rect x="3" y="5.6" width="18" height="2.6" rx="1.3"/>'
            '<rect x="6" y="10.7" width="12" height="2.6" rx="1.3"/>'
            '<rect x="3" y="15.8" width="18" height="2.6" rx="1.3"/>'
        ),
        "moon": '<path d="M14.2 2.8a8.4 8.4 0 1 0 7 13.2A6.6 6.6 0 0 1 14.2 2.8z"/>',
        "clock": '<circle cx="12" cy="12" r="8"/><path d="M12 7.2V12.2l3.4 2"/>',
    }
    if name in ("wind", "clock"):
        paint = 'fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"'
    else:
        paint = 'fill="currentColor" stroke="none"'
    return f'<svg class="ic" viewBox="0 0 24 24" aria-hidden="true" {paint}>{shapes[name]}</svg>'

def icon_text(name):
    """Fallback text glyphs that render reliably in headless Chrome.

    If the SVG fails to draw, show these instead.
    """
    glyphs = {
        "cloud": "☁",
        "wind": "💨",
        "haze": "🌫",
        "moon": "🌙",
        "clock": "🕘",
    }
    return f'<span style="font-size:1em;vertical-align:-.18em">{glyphs[name]}</span>'

def hm(t):
    """12-hour clock with an explicit a/p, so 6:30p–6:10a does not look reversed."""
    return t.strftime("%-I:%M") + ("a" if t.hour < 12 else "p")

# --- month graphic (horizon trails, public-facing) ---
W = {}
for t, w in wx.items():
    W[t] = (w["cloud"], w["wind"], w["gust"], w["cspread"], w["gspread"],
            w["eff"], w["smoke"])

mn = ephem.Moon()
# Calendar covers only days with an evening forecast, starting today.
last = today
for i in range(16):
    day = today + dt.timedelta(days=i)
    hrs = [W[k] for k in W if getattr(k, "tzinfo", None) and k.date() == day and 18 <= k.hour <= 23]
    if len(hrs) >= 6:
        last = day
    elif i > 0:
        break
dates = []
d0 = today
while d0 <= last:
    dates.append(d0)
    d0 += dt.timedelta(days=1)
if last.month == today.month:
    rng = f"{today:%b %-d}–{last.day}"
else:
    rng = f"{today:%b %-d}–{last:%b %-d}"

# Build a Sunday-start month grid calendar
cells = ""
green_days = []
for day in dates:
    tt = dt.datetime(day.year, day.month, day.day, 21, tzinfo=tz)
    obs.date = ephem.Date(tt.astimezone(dt.timezone.utc).replace(tzinfo=None))
    mn.compute(obs)
    il = mn.phase / 100
    wax = ephem.Moon(ephem.Date(obs.date) + 1).phase > mn.phase
    e = "🌑🌒🌓🌔🌕🌖🌗🌘"[
        0 if il < 0.06 else 4 if il > 0.94 else (1 if il < 0.35 else 2 if il < 0.65 else 3) if wax else (7 if il < 0.35 else 6 if il < 0.65 else 5)
    ]
    ev = [dt.datetime(day.year, day.month, day.day, 18, tzinfo=tz) + dt.timedelta(minutes=10 * i) for i in range(37)]
    upm = [alt(ephem.Moon(), t) > 0 for t in ev]
    fm = lambda t: t.strftime("%-I%p").lower().replace("m", "").replace("12a", "12a")
    if all(upm):
        ml = "all eve"
    elif not any(upm):
        ml = "down"
    elif upm[0]:
        ml = f"sets {fm(ev[upm.index(False)])}"
    else:
        ml = f"rises {fm(ev[upm.index(True)])}"
    mlh = f'<div class="mo">{e}<span class="ml2">{ml}</span></div>'
    hrs = [W[k] for k in W if getattr(k, "tzinfo", None) and k.date() == day and 18 <= k.hour <= 23]
    if not hrs:
        cells += '<div class="d e"></div>'
        continue
    c = sum(x[5] for x in hrs) / len(hrs)  # layer-weighted cloud
    w = max(x[1] for x in hrs)
    g = max(x[2] for x in hrs)
    disagree = sum(1 for x in hrs if x[3] > 30 or x[4] > 10) > len(hrs) / 2
    smoke = sum(1 for x in hrs if x[6]) > len(hrs) / 2
    ok = c <= MAX_CLOUD and w < MAX_WIND and g < MAX_GUST and not disagree and not smoke
    cls = "g" if ok else ("y" if c <= 60 and w < 15 else "rd")
    wxcell = (f'<div class="x">{icon("cloud")} {c:.0f}%{" " + icon("haze") if smoke else ""}</div>'
              f'<div class="x">{icon("wind")} {w:.0f}</div>')
    if ok:
        green_days.append(day)
    dn = f"{day:%b} {day.day}" if day.day == 1 and day.month != today.month else str(day.day)
    cells += f'<div class="d {cls}"><div class="dn">{dn}</div>{mlh}{wxcell}</div>'

# Week starts Sunday, same as the SMTWTFS headers.
pad_n = (today.weekday() + 1) % 7
pad = "".join('<div class="d e"></div>' for _ in range(pad_n))
trail = (pad_n + len(dates)) % 7
if trail:
    pad_after = "".join('<div class="d e"></div>' for _ in range(7 - trail))
else:
    pad_after = ""
cells += pad_after

R, C = 440, 480
COL = ["#f2b632", "#3fa7f5", "#e8573f", "#46c96b", "#e0e0e0"]

def xy(al, az):
    r = (90 - al) / 90 * R
    a = math.radians(az)
    return C - r * math.sin(a), C - r * math.cos(a)

sv = f'<svg width="960" height="960" viewBox="0 0 960 960"><circle cx="{C}" cy="{C}" r="{R}" fill="#0b1230" stroke="#3a4a85" stroke-width="3"/>'
sv += f'<circle cx="{C}" cy="{C}" r="{R*60/90}" fill="#0e1738" stroke="#2b3970" stroke-width="2"/><circle cx="{C}" cy="{C}" r="{R*30/90}" fill="none" stroke="#2b3970" stroke-width="2"/>'
for lab2, az in (("N", 0), ("E", 90), ("S", 180), ("W", 270)):
    x, y = xy(5, az)
    sv += f'<text x="{x}" y="{y+12}" fill="#c9d3f5" font-size="36" font-weight="700" text-anchor="middle">{lab2}</text>'

# Find a real clear-ish night from the forecast to draw trails for, instead of mid-month (Dec 15)
# We'll pick the first GO night in the forecast period, or fall back to a low-cloud night
def ok(day):
    """Check if a day is a GO night based on weather thresholds."""
    tt = dt.datetime(day.year, day.month, day.day, 21, tzinfo=tz)
    obs.date = ephem.Date(tt.astimezone(dt.timezone.utc).replace(tzinfo=None))
    mn.compute(obs)
    c, w, g, disagree, smoke = None, None, None, False, False
    hrs = [W[k] for k in W if getattr(k, "tzinfo", None) and k.date() == day and 18 <= k.hour <= 23]
    if hrs:
        c = sum(x[5] for x in hrs) / len(hrs)
        w = max(x[1] for x in hrs)
        g = max(x[2] for x in hrs)
        disagree = sum(1 for x in hrs if x[3] > 30 or x[4] > 10) > len(hrs) / 2
        smoke = sum(1 for x in hrs if x[6]) > len(hrs) / 2
    return c <= MAX_CLOUD and w < MAX_WIND and g < MAX_GUST and not disagree and not smoke

clear_nights = [day for day in dates if ok(day)]
if clear_nights:
    demo_day = clear_nights[0]
else:
    # Fall back to the night with lowest cloud + wind, or today if nothing else available
    best_day = None
    best_score = float('inf')
    for day in dates:
        tt = dt.datetime(day.year, day.month, day.day, 21, tzinfo=tz)
        obs.date = ephem.Date(tt.astimezone(dt.timezone.utc).replace(tzinfo=None))
        mn.compute(obs)
        c, w = None, None
        hrs = [W[k] for k in W if getattr(k, "tzinfo", None) and k.date() == day and 18 <= k.hour <= 23]
        if hrs:
            c = sum(x[5] for x in hrs) / len(hrs)
            w = max(x[1] for x in hrs)
            score = c + w * 2  # weight wind more heavily
            if score < best_score:
                best_score = score
                best_day = day
    demo_day = best_day if best_day else today

# Evening chart only: dark enough to observe, and before 11 PM.
# One numbered dot (8 PM) and an arrow toward bedtime. Direction lives in the key.
BEDTIME_HOUR, GLANCE_HOUR = 23, 20
bedtime = dt.datetime(demo_day.year, demo_day.month, demo_day.day, BEDTIME_HOUR, tzinfo=tz)
glance_clock = dt.datetime(demo_day.year, demo_day.month, demo_day.day, GLANCE_HOUR, tzinfo=tz)
day_start = dt.datetime(demo_day.year, demo_day.month, demo_day.day, 15, tzinfo=tz)

def first_below(threshold):
    t = day_start
    while t <= bedtime:
        if alt(sun, t) < threshold:
            return t
        t += dt.timedelta(minutes=10)
    return None

begin = first_below(-18) or first_below(-12) or dt.datetime(demo_day.year, demo_day.month, demo_day.day, 18, tzinfo=tz)
if begin > bedtime:
    begin = dt.datetime(demo_day.year, demo_day.month, demo_day.day, 18, tzinfo=tz)
eve = []
t = begin
while t <= bedtime:
    eve.append(t)
    t += dt.timedelta(minutes=10)
dot_when = "8 PM" if begin <= glance_clock else hm(begin)

def compass_at(b, t):
    hh = alt(b, t)
    names = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    return names[int((math.degrees(b.az) + 22.5) % 360 // 45)], round(hh)

def evening_track(b):
    """Useful path: at or above the altitude cutoff between dusk and 11 PM."""
    up = [t for t in eve if alt(b, t) >= MIN_ALT]
    if len(up) < min(6, len(eve)):  # about an hour, or the whole short window
        return None
    if glance_clock in up:
        mark = glance_clock
    elif glance_clock < up[0]:
        mark = up[0]
    else:
        mark = min(up, key=lambda t: abs((t - glance_clock).total_seconds()))
    comp, deg = compass_at(b, mark)
    where = f"{comp} {deg}°"
    climbs_late = up[0] > glance_clock
    drops = up[-1] + dt.timedelta(minutes=10) < bedtime
    if climbs_late and drops:
        where += f" · {hm(up[0])}–{hm(up[-1] + dt.timedelta(minutes=10))}"
    elif climbs_late:
        where += f" · from {hm(up[0])}"
    elif drops:
        where += f" · til {hm(up[-1] + dt.timedelta(minutes=10))}"
    return up, mark, where, deg

# Highest first, not "most fun." Fun only breaks a tie, and a fun 1–2 target
# doesn't take a slot while five better-rated ones are also well up.
picked = []
for n, ra, de, f, mo in T:
    tr = evening_track(body(ra, de))
    if not tr:
        continue
    up, mark, where, deg = tr
    picked.append((deg, int(f), len(up), n, ra, de, int(mo), where))
preferred = [r for r in picked if r[1] >= 3]
pool = preferred if len(preferred) >= 5 else picked
pool.sort(key=lambda r: (-r[0], -r[1], -r[2]))
rows = pool[:5]

sv += "<defs>"
for i, col in enumerate(COL):
    sv += (
        f'<marker id="ah{i}" markerWidth="12" markerHeight="12" refX="10" refY="6" '
        f'orient="auto" markerUnits="userSpaceOnUse">'
        f'<path d="M0,1 L11,6 L0,11 Z" fill="{col}"/>'
        f"</marker>"
    )
sv += "</defs>"
for lab, aalt in (("60°", 60), ("30°", 30)):
    x, y = xy(aalt + 2, 48)
    sv += (
        f'<text x="{x:.0f}" y="{y:.0f}" fill="#8ea0d4" font-size="20" font-weight="700" '
        f'text-anchor="middle" stroke="#0b1230" stroke-width="5" paint-order="stroke">{lab}</text>'
    )

dots = []
for i, (_deg, f, _, n, ra, de, mo, where) in enumerate(rows):
    b = body(ra, de)
    up, mark, _where, _deg2 = evening_track(b)
    segs = [[]]
    for t in eve:
        al = alt(b, t)
        if al >= MIN_ALT:
            segs[-1].append(xy(al, math.degrees(b.az)))
        elif segs[-1]:
            segs.append([])
    drawn = [sg for sg in segs if len(sg) > 1]
    for j, sg in enumerate(drawn):
        end = f' marker-end="url(#ah{i})"' if j == len(drawn) - 1 else ""
        pts = " ".join(f"{x:.0f},{y:.0f}" for x, y in sg)
        sv += (
            f'<polyline points="{pts}" fill="none" stroke="{COL[i]}" stroke-width="6" '
            f'stroke-linecap="round" stroke-linejoin="round"{end}/>'
        )
    al = alt(b, mark)
    dots.append((i, *xy(al, math.degrees(b.az))))
for i, x, y in dots:
    sv += f'<circle cx="{x:.0f}" cy="{y:.0f}" r="18" fill="{COL[i]}" stroke="#0b1230" stroke-width="3"/>'
    sv += (
        f'<text x="{x:.0f}" y="{y:.0f}" fill="#0b1230" font-size="22" font-weight="800" '
        f'text-anchor="middle" dominant-baseline="central">{i + 1}</text>'
    )
sv += "</svg>"

key = "".join(
    f'<div class="kr"><span class="kd" style="background:{COL[i]}">{i+1}</span>'
    f'<span class="o">{html.escape(n)}{" " + icon("moon") if mo else ""}</span>'
    f'<span class="t">{html.escape(where)}</span></div>'
    for i, (_deg, f, _, n, ra, de, mo, where) in enumerate(rows)
)

H = f'''<html><head><style>body{{margin:0;background:linear-gradient(#070b1f,#111a3d);font-family:Inter,Helvetica,Arial,sans-serif;color:#e8ecff}}
.w{{padding:50px 44px}} h1{{font-size:64px;margin:0}} .sub{{font-size:28px;color:#9fb0e6;margin:8px 0 24px}}
.cal{{display:grid;grid-template-columns:repeat(7,1fr);gap:8px}} .hd{{text-align:center;font-size:24px;color:#7f90c8}}
.d{{background:#18224a;border-radius:14px;padding:8px 4px;text-align:center;min-height:118px}} .e{{background:none}}
.dn{{font-size:26px;font-weight:700}} .mo{{font-size:30px;margin:4px 0;display:flex;align-items:center;justify-content:center;gap:4px}} .x{{font-size:22px;color:#c9d3f5;text-align:center}} .nf{{color:#56638f}} .ml2{{font-size:19px;color:#ffe9a8}}
.g{{background:#155c3a;outline:3px solid #3ddc84}} .y{{background:#5a4a14}} .rd{{background:#4a1d26}} .p{{opacity:.35}}
.k{{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:14px 0 30px}} .ch{{font-size:26px;padding:6px 16px;border-radius:12px}} .g2{{background:#155c3a;outline:3px solid #3ddc84}} .y2{{background:#5a4a14}} .r2{{background:#4a1d26}} .kt{{font-size:24px;color:#9fb0e6;width:100%}} h2{{font-size:44px;color:#ffd36b;margin:0 0 6px}} .h2s{{font-size:26px;color:#9fb0e6;margin:0 0 16px;line-height:1.45}}
.c{{background:#18224a;border-radius:22px;padding:14px 26px}}
.sk{{text-align:center}} .kr{{display:flex;align-items:center;font-size:34px;line-height:1.8;border-bottom:1px solid #26315e}} .kd{{width:44px;height:44px;border-radius:22px;color:#0b1230;font-weight:800;text-align:center;line-height:44px;margin-right:16px}} .f{{font-size:27px;color:#9fb0e6;margin-top:22px;line-height:1.6}} .o{{flex:1}} .t{{flex:none;margin-left:16px;text-align:right;color:#d5def8;white-space:nowrap;font-size:28px}} .ic{{width:1em;height:1em;vertical-align:-.18em;display:inline-block}}</style></head><body><div class="w">
<h1>Go / No-Go</h1><div class="sub">{PLACE} · Deep-sky targets · {rng} · updated {today:%b %-d}</div>
<div class="cal">{"".join(f'<div class="hd">{x}</div>' for x in "SMTWTFS")}{pad}{cells}</div>
<div class="k"><span class="ch g2">Clear + calm</span><span class="ch y2">Iffy</span><span class="ch r2">No</span><span class="kt">Moon icon + when it rises/sets 6 PM–midnight · {icon("cloud")} weighted cloud % · {icon("wind")} wind mph · {icon("haze")} smoke/haze · green = 6–11 PM weighted average · yellow also means models disagree</span></div>
<h2>Where to look before 11</h2><div class="h2s">Highest 5 that clear {MIN_ALT:.0f}° on {demo_day.strftime("%b %-d")}. Number is {dot_when}, or when it climbs past {MIN_ALT:.0f}°. Arrow is 11 PM. Rings are 30° and 60° up.</div><div class="sk">{sv}</div><div class="c">{key}</div>
<div class="f"><div>{icon("clock")} {demo_day.strftime("%b %-d")} · dark until 11 PM · looking straight up, N at top, center overhead</div><div>{icon("moon")} = still worth it with the moon up · Weather data: Open-Meteo (CC BY 4.0) · Forecast guidance only</div></div></div></body></html>'''

html_path = os.path.join(HERE, "month.html")
png_name = f"month_{LAB[:3].lower()}.png"
png_path = os.path.join(HERE, png_name)
thumb_name = f"thumb_{LAB[:3].lower()}.png"
thumb_path = os.path.join(HERE, thumb_name)
open(html_path, "w").write(H)

if not os.path.exists(CHROME):
    raise SystemExit(f"ERROR: Chrome not found at {CHROME} (set SKYCHECK_CHROME)")

from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=CHROME)
    page = browser.new_page(viewport={"width": 1080, "height": 800})
    page.goto("file://" + html_path)
    page.wait_for_timeout(300)
    page.screenshot(path=png_path, full_page=True)
    # Calendar-only 4:3 thumbnail for post cards.
    page.add_style_tag(content=".sk, .c, .f, h2, .h2s { display: none; }")
    page.set_viewport_size({"width": 1080, "height": 810})
    page.screenshot(path=thumb_path)
    browser.close()

print()
print(f"Graphic: {png_path}")
print(f"Thumbnail: {thumb_path}")
if green_days:
    print("Green on the calendar: " + ", ".join(d.strftime("%a %-d") for d in green_days))
else:
    print("No green nights on the calendar.")
