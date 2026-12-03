#!/usr/bin/env python3
"""Compare archived skycheck forecasts with Open-Meteo's historical actuals.

Reads the local history written by skycheck.py, fetches ERA5 archive data for
nights that are old enough, and writes accuracy.json + accuracy.html (with an
inline SVG chart) next to the history.

Usage: ./verify_forecast.py [--history-dir DIR] [--out-dir DIR]

No third-party packages required.
"""
import argparse
import datetime as dt
import glob
import json
import os
import shutil
import urllib.request
from zoneinfo import ZoneInfo

LAT, LON = "46.72", "-94.40"
TZ_NAME = "America/Chicago"
MAX_CLOUD, MAX_WIND, MAX_GUST = 30, 10, 20
ARCHIVE_DELAY_DAYS = 5  # ERA5 archive typically lags ~5 days


def fetch_json(url, tries=3, timeout=30):
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as r:
                return json.load(r)
        except Exception as e:
            last = e
            if i + 1 < tries:
                import time
                time.sleep(5 * (i + 1))
    raise RuntimeError(f"fetch failed after {tries} tries: {last}")


def load_history(history_dir):
    runs = []
    for path in sorted(glob.glob(os.path.join(history_dir, "*.json"))):
        if os.path.basename(path) in ("accuracy.json",):
            continue
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            run_date = dt.date.fromisoformat(os.path.basename(path)[:10])
        except Exception:
            continue
        runs.append((run_date, data))
    return runs


def effective_cloud(h):
    """Same layer weighting skycheck.py uses for its GO decision."""
    total = h.get("cloud") or 0
    vals = [0.6 * total]
    for key, weight in (("cloud_low", 1.0), ("cloud_mid", 0.8), ("cloud_high", 0.4)):
        if h.get(key) is not None:
            vals.append(weight * h[key])
    return min(100.0, max(vals))


def fetch_actuals(start, end):
    if start > end:
        return {}
    url = (
        f"https://archive-api.open-meteo.com/v1/archive?latitude={LAT}&longitude={LON}"
        f"&start_date={start.isoformat()}&end_date={end.isoformat()}"
        f"&hourly=cloud_cover,cloud_cover_low,cloud_cover_mid,cloud_cover_high,"
        f"wind_speed_10m,wind_gusts_10m"
        f"&wind_speed_unit=mph&timezone={TZ_NAME}"
    )
    hourly = fetch_json(url)["hourly"]
    out = {}
    for i, t in enumerate(hourly["time"]):
        d = dt.datetime.fromisoformat(t)
        if 18 <= d.hour <= 23:
            out.setdefault(d.date(), []).append(dict(
                hour=d.hour,
                cloud=hourly["cloud_cover"][i],
                cloud_low=hourly["cloud_cover_low"][i],
                cloud_mid=hourly["cloud_cover_mid"][i],
                cloud_high=hourly["cloud_cover_high"][i],
                wind=hourly["wind_speed_10m"][i],
                gust=hourly["wind_gusts_10m"][i],
            ))
    return out


def hour_cloud(h):
    # New history stores the weighted value; archive rows get it computed from
    # layers; very old history only has total cover, so use that.
    if "effective_cloud" in h:
        return h["effective_cloud"]
    if any(h.get(k) is not None for k in ("cloud_low", "cloud_mid", "cloud_high")):
        return effective_cloud(h)
    return h["cloud"]


def summarize(hours):
    if not hours or any(h.get(k) is None for h in hours for k in ("cloud", "wind", "gust")):
        return None
    cloud = sum(hour_cloud(h) for h in hours) / len(hours)
    wind = max(h["wind"] for h in hours)
    gust = max(h["gust"] for h in hours)
    return dict(
        cloud=round(cloud, 1), wind=round(wind, 1), gust=round(gust, 1),
        green=cloud <= MAX_CLOUD and wind < MAX_WIND and gust < MAX_GUST,
    )


def build_report(runs, actuals):
    samples = []
    for run_date, data in runs:
        for night in data.get("nights", []):
            try:
                night_date = dt.date.fromisoformat(night["date"])
            except Exception:
                continue
            lead = (night_date - run_date).days
            if lead < 0 or lead > 10 or night_date not in actuals:
                continue
            fc_hours = night.get("evening") or []
            if len(fc_hours) < 6 or any(h.get("cloud") is None for h in fc_hours):
                continue
            fc = summarize(fc_hours)
            ac = summarize(actuals[night_date])
            if not fc or not ac:
                continue
            samples.append(dict(
                run_date=run_date.isoformat(), date=night_date.isoformat(), lead=lead,
                forecast=fc, actual=ac,
                forecast_rating=night.get("rating", "?"),
                cloud_error=round(ac["cloud"] - fc["cloud"], 1),
                abs_cloud_error=round(abs(ac["cloud"] - fc["cloud"]), 1),
                green_correct=fc["green"] == ac["green"],
                go_correct=(night.get("rating") == "GO") == ac["green"],
            ))

    # One row per night in the detail table: use the shortest lead available.
    by_night = {}
    for s in samples:
        cur = by_night.get(s["date"])
        if cur is None or s["lead"] < cur["lead"]:
            by_night[s["date"]] = s

    # Compute lead-time stats
    leads = []
    for lead in range(0, 11):
        rows = [s for s in samples if s["lead"] == lead]
        if rows:
            leads.append(dict(
                lead=lead, n=len(rows),
                cloud_mae=round(sum(s["abs_cloud_error"] for s in rows) / len(rows), 1),
                green_accuracy=round(100 * sum(1 for s in rows if s["green_correct"]) / len(rows)),
            ))

    go_rows = [s for s in samples if s["forecast_rating"] == "GO"]
    overall = dict(
        samples=len(samples), nights=len(by_night),
        cloud_mae=round(sum(s["abs_cloud_error"] for s in samples) / len(samples), 1) if samples else None,
        green_accuracy=round(100 * sum(1 for s in samples if s["green_correct"]) / len(samples)) if samples else None,
        go_nights=len(go_rows),
        go_precision=round(100 * sum(1 for s in go_rows if s["actual"]["green"]) / len(go_rows)) if go_rows else None,
    )
    return dict(
        generated=dt.datetime.now(ZoneInfo(TZ_NAME)).isoformat(timespec="seconds"),
        criteria=dict(max_cloud=MAX_CLOUD, max_wind=MAX_WIND, max_gust=MAX_GUST),
        overall=overall, by_lead=leads, recent=sorted(by_night.values(), key=lambda s: s["date"], reverse=True)[:30],
    )


def svg_chart(leads):
    width, height, pad = 720, 240, 36
    if not leads:
        return f'<p class="muted">No verified nights yet. Archive data usually lags {ARCHIVE_DELAY_DAYS} days.</p>'
    max_mae = max(20.0, max(x["cloud_mae"] for x in leads))
    n = len(leads)
    bw = (width - 2 * pad) / n
    bars = []
    for i, x in enumerate(leads):
        h = (height - 2 * pad) * (x["cloud_mae"] / max_mae)
        bx = pad + i * bw + bw * 0.2
        by = height - pad - h
        bars.append(
            f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw*0.6:.1f}" height="{h:.1f}" rx="4" fill="#3fa7f5"/>'
            f'<text x="{bx + bw*0.3:.1f}" y="{by - 6:.1f}" fill="#e8ecff" font-size="13" text-anchor="middle">{x["cloud_mae"]:.0f}</text>'
            f'<text x="{bx + bw*0.3:.1f}" y="{height - pad + 20:.1f}" fill="#9fb0e6" font-size="13" text-anchor="middle">{x["lead"]}d</text>'
        )
    return (
        f'<svg viewBox="0 0 {width} {height}" width="100%" role="img" aria-label="Average cloud-cover error by days ahead">'
        f'<line x1="{pad}" y1="{height-pad}" x2="{width-pad}" y2="{height-pad}" stroke="#3a4a85"/>'
        f'<text x="{pad}" y="20" fill="#9fb0e6" font-size="13">Average cloud-cover error (%) by days ahead</text>'
        + "".join(bars) + "</svg>"
    )


def badge(text, kind):
    return f'<span class="badge badge--{kind}">{text}</span>'


def rating_badge(rating):
    kind = {"GO": "go", "MAYBE": "maybe", "NO": "no"}.get(rating, "unknown")
    return badge(rating, kind)


def report_rows(report):
    rows = "".join(
        f'<tr><td>{dt.date.fromisoformat(r["date"]).strftime("%b %-d")}</td>'
        f'<td class="num">{r["forecast"]["cloud"]:.0f}/{r["forecast"]["wind"]:.0f}/{r["forecast"]["gust"]:.0f}</td>'
        f'<td class="num">{r["actual"]["cloud"]:.0f}/{r["actual"]["wind"]:.0f}/{r["actual"]["gust"]:.0f}</td>'
        f'<td>{badge("Yes", "correct") if r["green_correct"] else badge("No", "incorrect")}</td>'
        f'<td>{rating_badge(r["forecast_rating"])}</td>'
        f'<td class="num">{r["cloud_error"]:+.0f}</td></tr>'
        for r in report["recent"]
    )
    lead_rows = "".join(
        f'<tr><td>{x["lead"]} day{"s" if x["lead"] != 1 else ""}</td><td class="num">{x["n"]}</td>'
        f'<td class="num">{x["cloud_mae"]}%</td><td class="num">{x["green_accuracy"]}%</td></tr>'
        for x in report["by_lead"]
    )
    return rows, lead_rows


def generated_label(report):
    try:
        ts = dt.datetime.fromisoformat(report["generated"])
    except (KeyError, ValueError):
        return report.get("generated", "")
    return ts.strftime("%B %-d, %Y at %-I:%M %p")


def render_report_body(report):
    o = report["overall"]
    rows, lead_rows = report_rows(report)
    chart = svg_chart(report["by_lead"])

    if o["samples"]:
        if o["go_nights"]:
            go_green = round(o["go_nights"] * (o["go_precision"] or 0) / 100)
            go_stat = (
                f'<li><strong>{go_green} of {o["go_nights"]}</strong>'
                '<span>GO forecasts were actually green</span></li>'
            )
        else:
            go_stat = (
                '<li><strong>—</strong>'
                '<span>No GO forecasts verified yet</span></li>'
            )
        stats = f'''<ul class="accuracy-report__stats">
  <li><strong>{o["samples"]}</strong><span>Forecasts checked over {o["nights"]} nights</span></li>
  <li><strong>{o["cloud_mae"]}%</strong><span>Average cloud-cover error</span></li>
  <li><strong>{o["green_accuracy"]}%</strong><span>Green-night calls correct</span></li>
  {go_stat}
</ul>'''
    else:
        stats = '<p class="notice--info">No verified nights yet. Archive data usually lags about 5 days.</p>'

    return f'''<div class="accuracy-report">
<p class="accuracy-report__intro"><strong>What this page shows:</strong> how close the stargazing forecast came to the weather that actually happened. Each forecast is compared with archived observations for the same night.</p>

{stats}

<p class="accuracy-report__note"><strong>What “green” means:</strong> from 6–11 PM, weighted cloud cover is {MAX_CLOUD}% or less, wind is under {MAX_WIND} mph, and gusts are under {MAX_GUST} mph.</p>

<p class="accuracy-report__updated">Updated {generated_label(report)}.</p>

<h2>Skill by lead time</h2>
<p class="accuracy-report__note">How cloud-cover error changes when the forecast looks further ahead. “Lead” is the number of days before the night.</p>
<div class="card accuracy-report__chart-card">
{chart}
<table class="accuracy-report__table">
<thead><tr><th>Days ahead</th><th>Forecasts</th><th>Avg. cloud error</th><th>Green call correct</th></tr></thead>
<tbody>
{lead_rows}
</tbody>
</table>
</div>

<h2>Recent nights</h2>
<p class="accuracy-report__note">The latest verified nights. Forecast values are the final day-of forecast; actual values come from archived weather data. Each value is cloud cover / wind / gusts.</p>
<div class="card accuracy-report__recent-card">
<table class="accuracy-report__table accuracy-report__recent">
<thead><tr><th>Night</th><th>Forecast</th><th>Actual</th><th>Green?</th><th>Call</th><th>Error</th></tr></thead>
<tbody>
{rows}
</tbody>
</table>
</div>
</div>'''


def write_html(path, report):
    body = render_report_body(report)
    doc = (
        '<!doctype html><html><head><meta charset="utf-8">\n'
        '<title>Forecast accuracy</title>\n'
        '<style>\n'
        'body{margin:0;background:#070b1f;color:#e8ecff;font-family:Inter,Helvetica,Arial,sans-serif;line-height:1.6}\n'
        '.accuracy-report{max-width:820px;margin:0 auto;padding:36px 24px}\n'
        '.accuracy-report h2{font-size:22px;color:#ffd36b;margin:34px 0 6px}\n'
        '.accuracy-report__intro{font-size:17px;color:#c9d3f5}\n'
        '.accuracy-report__stats{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:24px 0;padding:0;list-style:none}\n'
        '.accuracy-report__stats li{background:#18224a;border:1px solid #26315e;border-radius:12px;padding:16px 18px}\n'
        '.accuracy-report__stats strong{display:block;color:#e0a458;font-size:28px;line-height:1.15;font-variant-numeric:tabular-nums}\n'
        '.accuracy-report__stats span{display:block;margin-top:3px;color:#c9d3f5;font-size:14px}\n'
        '.accuracy-report__note{color:#c9d3f5;font-size:14px}\n'
        '.accuracy-report__updated{color:#9fb0e6;font-size:13px;letter-spacing:.02em}\n'
        '.accuracy-report .card{background:#18224a;border:1px solid #26315e;border-radius:12px;padding:18px 20px;margin:14px 0;overflow-x:auto}\n'
        '.accuracy-report__chart-card{padding-top:12px}\n'
        '.accuracy-report__table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}\n'
        '.accuracy-report__table th,.accuracy-report__table td{text-align:left;padding:8px 10px;border-bottom:1px solid #26315e}\n'
        '.accuracy-report__table thead th{color:#9fb0e6;font-weight:600;border-bottom:2px solid #3a4a85}\n'
        '.accuracy-report__table tbody tr:last-child td{border-bottom:0}\n'
        '.accuracy-report__table .num{white-space:nowrap}\n'
        '.accuracy-report__table td{white-space:nowrap}\n'
        '.accuracy-report__table th{white-space:normal}\n'
        '.accuracy-report__recent{font-size:12px}\n'
        '.accuracy-report__recent th,.accuracy-report__recent td{padding:6px}\n'
        '.badge{display:inline-block;padding:2px 8px;border-radius:999px;font-size:12px;font-weight:700;letter-spacing:.02em;line-height:1.6}\n'
        '.badge--go,.badge--correct{background:rgba(70,190,120,.18);color:#7fe3a4;border:1px solid rgba(70,190,120,.45)}\n'
        '.badge--maybe{background:rgba(240,190,80,.16);color:#ffd36b;border:1px solid rgba(240,190,80,.42)}\n'
        '.badge--no,.badge--incorrect{background:rgba(235,90,90,.16);color:#ff9b9b;border:1px solid rgba(235,90,90,.42)}\n'
        '@media(max-width:560px){.accuracy-report__stats{grid-template-columns:1fr}.accuracy-report__recent th:last-child,.accuracy-report__recent td:last-child{display:none}}\n'
        '</style></head><body>\n'
        + body +
        '\n</body></html>'
    )
    with open(path, "w", encoding="utf-8") as f:
        f.write(doc)


def main():
    default_hist = os.path.join(os.path.dirname(__file__), "history")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--history-dir", default=default_hist)
    ap.add_argument("--out-dir", default=None, help="defaults to --history-dir")
    args = ap.parse_args()
    out_dir = args.out_dir or args.history_dir
    os.makedirs(out_dir, exist_ok=True)

    runs = load_history(args.history_dir)
    if not runs:
        print(f"No history in {args.history_dir}")
        return

    nights = []
    for _, data in runs:
        for n in data.get("nights", []):
            try:
                nights.append(dt.date.fromisoformat(n["date"]))
            except Exception:
                pass

    today = dt.datetime.now(ZoneInfo(TZ_NAME)).date()
    end = today - dt.timedelta(days=ARCHIVE_DELAY_DAYS)
    start = min(nights) if nights else end
    if start > end:
        print(f"Nothing old enough to verify yet (need archive through {end}).")
        actuals = {}
    else:
        actuals = fetch_actuals(start, min(end, max(nights)))

    report = build_report(runs, actuals)
    json_path = os.path.join(out_dir, "accuracy.json")
    html_path = os.path.join(out_dir, "accuracy.html")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    
    # Write standalone HTML file
    write_html(html_path, report)

    # Generate Jekyll partial for _includes/ (in repo root, not in _scripts/)
    repo_root = os.path.join(os.path.dirname(__file__), "..")
    includes_dir = os.path.join(repo_root, "_includes")
    os.makedirs(includes_dir, exist_ok=True)
    
    # Write the full report body used by _posts/2026-12-02-forecast-accuracy-report.md.
    partial_path = os.path.join(includes_dir, "accuracy_report.html")
    with open(partial_path, "w", encoding="utf-8") as f:
        f.write(render_report_body(report) + "\n")
    
    o = report["overall"]
    if o["samples"]:
        print(f"Verified {o['samples']} forecasts over {o['nights']} nights.")
        go = f"{o['go_precision']}%" if o["go_precision"] is not None else "n/a"
        print(f"Weighted cloud MAE {o['cloud_mae']}% · green accuracy {o['green_accuracy']}% · GO precision {go}")
    else:
        print("No verified nights yet (archive data lags ~5 days).")
    print(f"Report: {html_path}")


if __name__ == "__main__":
    main()
