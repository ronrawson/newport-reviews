"""Sync runner + JSON export + alerts.

    python -m reviews.sync               # full sync (what the daily job runs)
    python -m reviews.sync --export-only # rebuild JSON from the DB (after hide/feature edits)
    python -m reviews.sync --only revyoos_snapshot,csv
"""
from __future__ import annotations

import argparse
import json
import os
import smtplib
import sys
import traceback
from collections import defaultdict
from datetime import date, timedelta
from email.message import EmailMessage

from .core import (DATA, PLATFORMS, ROOT, apply_overrides, collapse_duplicates, connect, load_config,
                   now_iso, upsert)
from .sources import SOURCES

SITE_DATA = ROOT / "site" / "data"
ORDER = ["revyoos_snapshot", "csv", "manual", "google", "hostaway"]  # low -> high authority
PUBLIC_FIELDS = ("id", "source_platform", "property", "reviewer_display_name", "stay_month",
                 "rating_out_of_5", "title", "text", "host_reply", "review_date", "language", "featured")


def _stats(rows):
    by = defaultdict(list)
    for r in rows:
        by[r["source_platform"]].append(r["rating_out_of_5"])
    rated = [r["rating_out_of_5"] for r in rows if r["rating_out_of_5"] is not None]
    return {
        "count": len(rows),
        "average": round(sum(rated) / len(rated), 2) if rated else None,
        "platforms": {
            p: {"count": len(v), "average": round(sum(x for x in v if x is not None) / max(1, sum(1 for x in v if x is not None)), 2)}
            for p, v in sorted(by.items(), key=lambda kv: PLATFORMS.index(kv[0]))
        },
    }


def export(con, cfg) -> dict:
    """Publish site/data/{harbor,surf,all}.json (visible reviews only) + admin index."""
    enabled = {p for p, on in cfg["platforms_enabled"].items() if on}
    rows = [dict(r) for r in con.execute(
        "SELECT * FROM reviews ORDER BY featured DESC, review_date DESC, id")]
    public = [r for r in rows if not r["hidden"] and r["source_platform"] in enabled and (r["text"] or r["rating_out_of_5"])]
    disp = cfg.get("display", {})
    show_platform = disp.get("show_platform", True)
    # With attribution off, the platform never leaves the repo: not shown, not in the public JSON.
    fields = PUBLIC_FIELDS if show_platform else tuple(f for f in PUBLIC_FIELDS if f != "source_platform")
    SITE_DATA.mkdir(parents=True, exist_ok=True)
    generated = now_iso()
    counts = {}
    for key, subset in (("harbor", [r for r in public if r["property"] == "harbor"]),
                        ("surf", [r for r in public if r["property"] == "surf"]),
                        ("all", public)):
        payload = {
            "generated": generated,
            "property": key,
            "property_name": cfg["properties"][key]["name"] if key in cfg["properties"] else "Newport Retreat",
            "stats": _stats(subset),
            "display": disp,
            "reviews": [{k: (bool(r[k]) if k == "featured" else r[k]) for k in fields} for r in subset],
        }
        if not show_platform:
            payload["stats"].pop("platforms", None)
        (SITE_DATA / f"{key}.json").write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        counts[key] = payload["stats"]
    (SITE_DATA / "business.json").write_text(json.dumps(cfg["business"] | {
        "properties": {k: {"name": v["name"], "url": v["url"]} for k, v in cfg["properties"].items()}}), encoding="utf-8")
    # Admin index: everything, including hidden and platform-disabled rows (kept in the repo, not on the site)
    (DATA / "admin_reviews.json").write_text(json.dumps(
        {"generated": generated, "platforms_enabled": cfg["platforms_enabled"],
         "reviews": [{k: r[k] for k in (*PUBLIC_FIELDS, "hidden", "origin", "source_review_id", "aliases", "imported_at")} for r in rows]},
        ensure_ascii=False, indent=0), encoding="utf-8")
    return counts


def counts_table(con) -> str:
    q = """SELECT property, source_platform, count(*) n, round(avg(rating_out_of_5),2) avg,
           sum(hidden) hidden FROM reviews GROUP BY 1,2 ORDER BY 1,2"""
    lines = [f"{'property':8} {'platform':8} {'count':>5} {'avg':>5} {'hidden':>6}"]
    for r in con.execute(q):
        lines.append(f"{r['property']:8} {r['source_platform']:8} {r['n']:5} {r['avg'] or 0:5.2f} {r['hidden']:6}")
    tot = con.execute("SELECT count(*), round(avg(rating_out_of_5),2) FROM reviews").fetchone()
    lines.append(f"{'TOTAL':17} {tot[0]:5} {tot[1] or 0:5.2f}")
    return "\n".join(lines)


def send_email(subject: str, body: str, cfg) -> bool:
    user, pw = os.environ.get("GMAIL_USER"), os.environ.get("GMAIL_APP_PASSWORD")
    to = os.environ.get("ALERT_EMAIL") or cfg["alerts"].get("email_to")
    if not (user and pw and to):
        return False
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, user, to
    msg.set_content(body)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s:
        s.login(user, pw)
        s.send_message(msg)
    return True


def run(only=None, trigger="manual", export_only=False) -> int:
    cfg = load_config()
    con = connect()
    started = now_iso()
    log_lines, errors, status_counts, new_low = [], [], defaultdict(int), []

    def log(msg):
        print(msg, flush=True)
        log_lines.append(msg)

    if export_only and con.execute("SELECT count(*) FROM reviews").fetchone()[0] == 0:
        # Fresh repo with no database yet: load the offline sources so the site never publishes empty.
        log("empty database: loading snapshot/CSV/manual sources before export")
        export_only, only = False, {"revyoos_snapshot", "csv", "manual"}

    if not export_only:
        for name in ORDER:
            if only and name not in only:
                continue
            if name != "manual" and not cfg["sources_enabled"].get(name, True):
                log(f"{name}: disabled in config.json")
                continue
            try:
                recs = SOURCES[name](cfg, log)
            except Exception as e:  # one source failing must not block the others
                errors.append(f"{name}: {e}")
                log(f"{name}: FAILED - {e}")
                traceback.print_exc()
                continue
            cutoff = (date.today() - timedelta(days=21)).isoformat()
            for rec in recs:
                st = upsert(con, rec)
                status_counts[f"{name}:{st}"] += 1
                threshold = cfg["alerts"]["low_rating_threshold"]
                if (st == "new" and rec["rating_out_of_5"] is not None and rec["rating_out_of_5"] < threshold
                        and (rec["review_date"] or "") >= cutoff):
                    new_low.append(rec)
            con.commit()

    collapsed = collapse_duplicates(con)
    if collapsed:
        status_counts["duplicates_collapsed"] += collapsed
        log(f"dedupe: merged {collapsed} cross-source duplicates")
    apply_overrides(con)
    counts = export(con, cfg)
    table = counts_table(con)
    log("\n" + table)
    status = "failed" if errors else "ok"
    summary = {"changes": dict(status_counts), "published": {k: v["count"] for k, v in counts.items()},
               "new_low_ratings": len(new_low)}
    con.execute("INSERT INTO runs (started_at,finished_at,status,trigger,summary,error) VALUES (?,?,?,?,?,?)",
                (started, now_iso(), status, trigger, json.dumps(summary), "; ".join(errors) or None))
    con.commit()
    log(f"run {status}: {json.dumps(summary)}")

    # Alerts: only on failure or a fresh review under the threshold.
    alerts = []
    if errors:
        alerts.append(("Newport reviews sync FAILED", "Errors:\n" + "\n".join(errors) + "\n\nLog:\n" + "\n".join(log_lines)))
    for r in new_low:
        alerts.append((
            f"New {r['rating_out_of_5']}-star {r['source_platform']} review - {cfg['properties'][r['property']]['name']}",
            f"{r['reviewer_display_name']} ({r['review_date']}), {r['rating_out_of_5']}/5 on {r['source_platform']}\n\n"
            f"{r['text']}\n\nHide or feature it from the admin page. Review id: {r['id']}"))
    (DATA / "last_alerts.json").write_text(json.dumps([{"title": t, "body": b} for t, b in alerts], indent=1), encoding="utf-8")
    for t, b in alerts:
        try:
            if send_email(t, b, cfg):
                log(f"emailed: {t}")
        except Exception as e:
            log(f"email failed: {e}")
    return 1 if errors else 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma list of sources: " + ",".join(ORDER))
    ap.add_argument("--export-only", action="store_true")
    ap.add_argument("--trigger", default=os.environ.get("SYNC_TRIGGER", "manual"))
    a = ap.parse_args(argv)
    sys.exit(run(set(a.only.split(",")) if a.only else None, a.trigger, a.export_only))


if __name__ == "__main__":
    main()
