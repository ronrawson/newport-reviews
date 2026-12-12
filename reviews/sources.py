"""Source adapters. Each yields normalized records (see core.record). All are READ-ONLY."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

from .core import DATA, record, to_five, ymd

UA = {"User-Agent": "newport-reviews-sync/1.0"}


def _http(url, data=None, headers=None, method=None, timeout=60):
    h = dict(UA, **(headers or {}))
    if isinstance(data, dict):
        data = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _prop_by(cfg, key):
    return {str(v[key]): k for k, v in cfg["properties"].items() if v.get(key)}


# ---------------------------------------------------------------- Hostaway ---
# Hostaway channel ids -> our platform names
HOSTAWAY_CHANNELS = {
    2018: "airbnb", 2005: "booking", 2002: "vrbo", 2009: "vrbo", 2010: "vrbo",
    2000: "direct", 2013: "direct",
}


def hostaway(cfg, log):
    cid, secret = os.environ.get("HOSTAWAY_ACCOUNT_ID"), os.environ.get("HOSTAWAY_API_KEY")
    if not (cid and secret):
        raise RuntimeError("HOSTAWAY_ACCOUNT_ID / HOSTAWAY_API_KEY not set")
    tok = _http("https://api.hostaway.com/v1/accessTokens", {
        "grant_type": "client_credentials", "client_id": cid, "client_secret": secret, "scope": "general",
    }, {"Content-Type": "application/x-www-form-urlencoded", "Cache-control": "no-cache"}, "POST")["access_token"]
    props = _prop_by(cfg, "hostaway_listing_id")
    out, off, raw_scale = [], 0, Counter()
    while True:  # GET only: never writes to Hostaway
        page = _http(f"https://api.hostaway.com/v1/reviews?limit=100&offset={off}",
                     headers={"Authorization": f"Bearer {tok}"}).get("result") or []
        for r in page:
            prop = props.get(str(r.get("listingMapId")))
            if not prop or r.get("type") != "guest-to-host":
                continue
            if r.get("status") not in (None, "published"):
                continue
            text = r.get("publicReview") or ""          # privateFeedback is never read
            if not text.strip() and r.get("rating") is None:
                continue
            platform = HOSTAWAY_CHANNELS.get(r.get("channelId"))
            if platform is None:
                name = str(r.get("channelName") or "").lower()
                platform = next((p for p in ("airbnb", "booking", "vrbo") if p[:4] in name), "direct")
            rating = r.get("rating")
            raw_scale[(platform, rating)] += 1
            # Hostaway reports ratings out of 10; Booking.com always is.
            scale = 10 if (platform == "booking" or (rating is not None and float(rating) > 5)) else 5
            dep = ymd(r.get("departureDate"))
            out.append(record(
                platform=platform, source_review_id=f"ha{r['id']}", origin="hostaway", property=prop,
                name=r.get("guestName") or r.get("reviewerName"), rating=to_five(rating, scale),
                text=text, review_date=r.get("submittedAt") or r.get("insertedOn") or dep,
                stay_month=dep[:7] if dep else None, host_reply=r.get("revieweeResponse") or "",
            ))
        if len(page) < 100:
            break
        off += 100
    log(f"hostaway: {len(out)} guest reviews; raw (platform, rating) counts: "
        + ", ".join(f"{k[0]}:{k[1]}x{v}" for k, v in sorted(raw_scale.items(), key=str)))
    return out


# ----------------------------------------------------- Google Business Profile ---
STARS = {"ONE": 1, "TWO": 2, "THREE": 3, "FOUR": 4, "FIVE": 5}


def _google_token():
    need = ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN")
    if not all(os.environ.get(k) for k in need):
        return None
    return _http("https://oauth2.googleapis.com/token", {
        "client_id": os.environ["GOOGLE_CLIENT_ID"], "client_secret": os.environ["GOOGLE_CLIENT_SECRET"],
        "refresh_token": os.environ["GOOGLE_REFRESH_TOKEN"], "grant_type": "refresh_token",
    }, method="POST")["access_token"]


def google_discover(cfg, log, tok):
    """Find accounts/{a}/locations/{l} for each property by matching its Place ID."""
    auth = {"Authorization": f"Bearer {tok}"}
    found = {}
    accts = _http("https://mybusinessaccountmanagement.googleapis.com/v1/accounts", headers=auth).get("accounts", [])
    want = _prop_by(cfg, "google_place_id")
    for a in accts:
        url = (f"https://mybusinessbusinessinformation.googleapis.com/v1/{a['name']}/locations"
               "?readMask=name,title,metadata&pageSize=100")
        for loc in _http(url, headers=auth).get("locations", []):
            prop = want.get((loc.get("metadata") or {}).get("placeId", ""))
            if prop:
                found[prop] = f"{a['name']}/{loc['name']}"   # accounts/x/locations/y
    log(f"google: discovered locations {found}")
    return found


def google(cfg, log):
    tok = _google_token()
    if tok is None:
        log("google: skipped (no OAuth secrets yet; Google reviews come from CSV/Revyoos snapshot)")
        return []
    locs = {k: v["google_location"] for k, v in cfg["properties"].items() if v.get("google_location")}
    if len(locs) < len(cfg["properties"]):
        locs.update({k: v for k, v in google_discover(cfg, log, tok).items() if k not in locs})
    out = []
    for prop, loc in locs.items():
        nxt = ""
        while True:
            url = f"https://mybusiness.googleapis.com/v4/{loc}/reviews?pageSize=50" + (f"&pageToken={nxt}" if nxt else "")
            j = _http(url, headers={"Authorization": f"Bearer {tok}"})
            for r in j.get("reviews", []):
                out.append(record(
                    platform="google", source_review_id=r["reviewId"], origin="google", property=prop,
                    name=(r.get("reviewer") or {}).get("displayName"), rating=float(STARS.get(r.get("starRating"), 0)) or None,
                    text=r.get("comment") or "", review_date=r.get("createTime"),
                    host_reply=(r.get("reviewReply") or {}).get("comment", ""),
                ))
            nxt = j.get("nextPageToken")
            if not nxt:
                break
    log(f"google: {len(out)} reviews")
    return out


# --------------------------------------------------------------------- CSV ---
# columns: date, platform, property, reviewer first name, rating, text, host reply
#   (+ optional: rating_scale, title, stay_month, id)

def _key(h):
    return h.strip().lower().replace(" ", "_")


def csv_files(cfg, log, folder: Path = DATA / "imports"):
    out = []
    for f in sorted(folder.glob("*.csv")):
        with f.open(newline="", encoding="utf-8-sig") as fh:
            for i, row in enumerate(csv.DictReader(fh), start=2):
                r = {_key(k): (v or "").strip() for k, v in row.items() if k}
                plat = r.get("platform", "").lower().replace(".com", "").replace(" ", "")
                plat = {"homeaway": "vrbo", "bookingcom": "booking"}.get(plat, plat)
                prop = r.get("property", "").lower()
                prop = "harbor" if prop.startswith("harbor") else "surf" if prop.startswith("surf") else prop
                if plat not in ("airbnb", "google", "booking", "vrbo", "direct") or prop not in ("harbor", "surf"):
                    log(f"csv: {f.name} line {i} skipped (platform/property not recognised)")
                    continue
                scale = float(r.get("rating_scale") or (10 if plat == "booking" and float(r.get("rating") or 0) > 5 else 5))
                name = r.get("reviewer_first_name") or r.get("reviewer") or r.get("name") or ""
                digest = hashlib.sha1(r.get("text", "").encode()).hexdigest()[:8]
                sid = r.get("id") or f"csv-{ymd(r.get('date'))}-{name}-{digest}"
                out.append(record(
                    platform=plat, source_review_id=sid, origin="csv", property=prop, name=name,
                    rating=to_five(r.get("rating"), scale), text=r.get("text", ""), title=r.get("title", ""),
                    review_date=r.get("date"), stay_month=r.get("stay_month") or None,
                    host_reply=r.get("host_reply", ""),
                ))
    log(f"csv: {len(out)} reviews from {folder.name}/")
    return out


def manual(cfg, log):
    """Reviews added on the admin screen live in data/manual_reviews.json."""
    p = DATA / "manual_reviews.json"
    if not p.exists():
        return []
    out = []
    for r in json.loads(p.read_text(encoding="utf-8")):
        out.append(record(
            platform=r["platform"], source_review_id=r["id"], origin="manual", property=r["property"],
            name=r.get("name"), rating=to_five(r.get("rating"), 5), text=r.get("text", ""),
            title=r.get("title", ""), review_date=r.get("date"), stay_month=r.get("stay_month") or None,
            host_reply=r.get("host_reply", ""),
        ))
    log(f"manual: {len(out)} reviews")
    return out


# -------------------------------------------------- Revyoos migration snapshot ---

def revyoos_snapshot(cfg, log, path: Path = DATA / "imports" / "revyoos_snapshot.json"):
    """One-time migration: every review Revyoos displayed on 2026-12-12."""
    if not path.exists():
        return []
    snap = json.loads(path.read_text(encoding="utf-8"))
    cols = snap["cols"]
    plat_map = {"revyoos": "direct", "airbnb": "airbnb", "booking": "booking", "vrbo": "vrbo", "google": "google"}
    out = []
    for row in snap["rows"]:
        r = dict(zip(cols, row))
        plat = plat_map.get(r["platform"])
        if not plat:
            continue
        out.append(record(
            platform=plat, source_review_id=f"rv{r['rid']}", origin="revyoos",
            property="harbor" if r["prop"] == "h" else "surf", name=r["name"], rating=r["rating"],
            text=r["text"], title=r.get("title") or "", review_date=r["date"], host_reply=r.get("reply") or "",
            language=r.get("lang") or "",
        ))
    log(f"revyoos snapshot: {len(out)} reviews")
    return out


SOURCES = {
    "hostaway": hostaway,
    "google": google,
    "csv": csv_files,
    "revyoos_snapshot": revyoos_snapshot,
    "manual": manual,
}
