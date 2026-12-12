"""Core: config, database, normalization, privacy scrubbing and de-duplication."""
from __future__ import annotations

import difflib
import hashlib
import html
import json
import re
import sqlite3
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DB_PATH = DATA / "reviews.db"
OVERRIDES_PATH = DATA / "overrides.json"

PLATFORMS = ["airbnb", "google", "booking", "vrbo", "direct"]
# Higher number wins when two sources hold the same review.
SOURCE_PRIORITY = {"hostaway": 40, "google": 40, "manual": 30, "csv": 20, "revyoos": 10}

SCHEMA = """
CREATE TABLE IF NOT EXISTS reviews (
  id TEXT PRIMARY KEY,
  source_platform TEXT NOT NULL,          -- airbnb|google|booking|vrbo|direct
  source_review_id TEXT NOT NULL,
  origin TEXT NOT NULL,                   -- hostaway|google|csv|revyoos|manual
  aliases TEXT DEFAULT '[]',              -- other origin:ids merged into this row
  property TEXT NOT NULL,                 -- harbor|surf
  reviewer_display_name TEXT,
  stay_month TEXT,                        -- YYYY-MM
  rating_out_of_5 REAL,
  title TEXT,
  text TEXT,
  host_reply TEXT,
  review_date TEXT,                       -- YYYY-MM-DD
  language TEXT,
  hidden INTEGER DEFAULT 0,
  featured INTEGER DEFAULT 0,
  imported_at TEXT,
  updated_at TEXT,
  UNIQUE(source_platform, source_review_id)
);
CREATE TABLE IF NOT EXISTS runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  started_at TEXT, finished_at TEXT, status TEXT,
  trigger TEXT, summary TEXT, error TEXT
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def load_config() -> dict:
    return json.loads((ROOT / "config.json").read_text(encoding="utf-8"))


def connect(path: Path = DB_PATH) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


# ---------------------------------------------------------------- privacy ---

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE = re.compile(r"(?<!\d)(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}(?!\d)")
_BOOKING_CODE = re.compile(r"\b(?:HM[A-Z0-9]{8}|HA-[A-Za-z0-9]{6,}|\d{10})\b")


_PLACEHOLDERS = {"there are no comments available for this review", "no comments", "n/a", "-", "."}


_TAG_BR = re.compile(r"<br\s*/?>", re.I)
_TAG_ANY = re.compile(r"</?[a-zA-Z][^>]*>")


def clean_markup(text: str | None) -> str:
    """Turn the HTML some sources send (<br/>, &#39;, &amp;) into plain text."""
    if not text:
        return ""
    t = _TAG_BR.sub("\n", text)
    t = _TAG_ANY.sub("", t)
    t = html.unescape(html.unescape(t))
    t = re.sub(r"[ \t]+\n", "\n", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def scrub(text: str | None) -> str:
    """Remove emails, phone numbers and booking/confirmation codes from free text."""
    text = clean_markup(text)
    if not text or norm_text(text) in _PLACEHOLDERS or text.strip() in _PLACEHOLDERS:
        return ""
    t = _EMAIL.sub("[email removed]", text)
    t = _BOOKING_CODE.sub("[removed]", t)
    t = _PHONE.sub("[phone removed]", t)
    return t.strip()


def display_name(raw: str | None) -> str:
    """First name + last initial only. 'lauren mcdivitt' -> 'Lauren M.'"""
    if not raw:
        return "Guest"
    raw = _EMAIL.sub("", raw)
    parts = [p for p in re.split(r"\s+", raw.strip()) if p and not p.isdigit()]
    if not parts:
        return "Guest"
    first = parts[0].strip(".,")
    first = first[:1].upper() + first[1:] if first.islower() else first
    if len(parts) == 1:
        return first
    last = parts[-1].strip(".,")
    return f"{first} {last[:1].upper()}." if last else first


def to_five(rating, scale: float) -> float | None:
    if rating in (None, ""):
        return None
    r = float(rating)
    out = r / scale * 5.0 if scale and scale != 5 else r
    return round(max(0.0, min(5.0, out)), 1)


def ymd(value) -> str | None:
    if not value:
        return None
    s = str(value).strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%m/%d/%Y", "%Y/%m/%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(s[:19] if "%H" in fmt else s[:10], fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    m = re.match(r"(\d{4}-\d{2}-\d{2})", s)
    return m.group(1) if m else None


def make_id(platform: str, source_id: str) -> str:
    return hashlib.sha1(f"{platform}:{source_id}".encode()).hexdigest()[:12]


def norm_text(t: str | None) -> str:
    t = unicodedata.normalize("NFKD", t or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return re.sub(r"[\W_]+", " ", t).strip()   # keeps non-Latin scripts (e.g. Chinese reviews)


def record(*, platform, source_review_id, origin, property, name, rating, text,
           review_date, stay_month=None, title="", host_reply="", language="") -> dict:
    """Build a normalized review record (the one shape every source produces)."""
    assert platform in PLATFORMS, platform
    assert property in ("harbor", "surf"), property
    d = ymd(review_date)
    return {
        "id": make_id(platform, str(source_review_id)),
        "source_platform": platform,
        "source_review_id": str(source_review_id),
        "origin": origin,
        "property": property,
        "reviewer_display_name": display_name(name),
        "stay_month": stay_month or (d[:7] if d else None),
        "rating_out_of_5": rating,
        "title": scrub(title),
        "text": scrub(text),
        "host_reply": scrub(host_reply),
        "review_date": d,
        "language": (language or "")[:5],
    }


# ------------------------------------------------------------------ dedupe ---

_LABELS = re.compile(r"(?im)^\s*(positive|negative)\s*:\s*")


def _cmp_text(t: str | None) -> str:
    """Text for comparison only: markup and Booking.com 'Positive:'/'Negative:' labels removed."""
    return norm_text(_LABELS.sub("", clean_markup(t)))


def _similar(a: str, b: str) -> bool:
    a, b = _cmp_text(a), _cmp_text(b)
    if not a or not b:
        return False
    if a[:80] == b[:80]:
        return True
    # Booking.com via Hostaway = "title + Positive + Negative"; other sources often keep only part of it.
    short, long_ = sorted((a, b), key=len)
    if len(short) >= 20 and short in long_:
        return True
    return difflib.SequenceMatcher(None, a[:600], b[:600]).ratio() >= 0.85


_NO_NAME = {"guest", "anonymous"}


def _first(n) -> str:
    return norm_text(n).split(" ")[0] if n else ""


def find_fuzzy(con, rec: dict, days: int = 21, other_origin_only: bool = False):
    """Same property + platform and a compatible reviewer name, then either
    near-identical text within the date window, or (when either side has no text) the
    same named reviewer and rating within 3 days."""
    if not rec["review_date"]:
        return None
    rows = con.execute(
        """SELECT * FROM reviews WHERE property=? AND source_platform=?
           AND abs(julianday(review_date)-julianday(?)) <= ? AND id != ?
           ORDER BY abs(julianday(review_date)-julianday(?))""",
        (rec["property"], rec["source_platform"], rec["review_date"], days, rec["id"], rec["review_date"]),
    ).fetchall()
    b = _first(rec["reviewer_display_name"])
    for r in rows:
        if other_origin_only and r["origin"] == rec["origin"]:
            continue
        a = _first(r["reviewer_display_name"])
        # "Tim" vs "Timothy" is the same person; "Guest"/"Anonymous" match anyone
        if a and b and a not in _NO_NAME and b not in _NO_NAME and not (a.startswith(b) or b.startswith(a)):
            continue
        if rec["text"] and r["text"]:
            if _similar(r["text"], rec["text"]):
                return r
        elif (a and a == b and a not in _NO_NAME and r["rating_out_of_5"] == rec["rating_out_of_5"]
              and abs((datetime.fromisoformat(r["review_date"]) - datetime.fromisoformat(rec["review_date"])).days) <= 3):
            return r
    return None


def collapse_duplicates(con) -> int:
    """Merge rows that are the same review arriving from two different sources
    (e.g. Hostaway and the Revyoos snapshot). The higher-priority source's row is kept;
    the other row's id becomes an alias so it is matched, not re-added, on later syncs.
    Rows named in overrides.json are left alone so a hide/feature is never lost."""
    ov = load_overrides()
    pinned = set(ov["hidden"]) | set(ov["featured"]) | set(ov["edits"])
    rows = con.execute("SELECT * FROM reviews").fetchall()
    rows.sort(key=lambda r: -SOURCE_PRIORITY.get(r["origin"], 0))
    gone, merged = set(), 0
    for keep in rows:
        if keep["id"] in gone or keep["id"] in pinned:
            continue
        keep_rec = dict(keep)
        while True:
            dup = find_fuzzy(con, keep_rec, other_origin_only=True)
            if dup is None or dup["id"] in pinned or \
                    SOURCE_PRIORITY.get(dup["origin"], 0) > SOURCE_PRIORITY.get(keep["origin"], 0):
                break
            cur = con.execute("SELECT * FROM reviews WHERE id=?", (keep["id"],)).fetchone()
            _merge(con, cur, dict(dup), now_iso())
            cur = con.execute("SELECT * FROM reviews WHERE id=?", (keep["id"],)).fetchone()
            aliases = set(json.loads(cur["aliases"] or "[]")) | set(json.loads(dup["aliases"] or "[]"))
            aliases.add(f'{dup["origin"]}:{dup["source_review_id"]}')
            con.execute("UPDATE reviews SET aliases=? WHERE id=?", (json.dumps(sorted(aliases)), keep["id"]))
            con.execute("DELETE FROM reviews WHERE id=?", (dup["id"],))
            gone.add(dup["id"])
            merged += 1
    con.commit()
    return merged


def upsert(con, rec: dict) -> str:
    """Insert or merge a record. Returns 'new' | 'updated' | 'unchanged' | 'merged'."""
    ts = now_iso()
    existing = con.execute("SELECT * FROM reviews WHERE id=?", (rec["id"],)).fetchone() or con.execute(
        "SELECT * FROM reviews WHERE source_platform=? AND source_review_id=?",
        (rec["source_platform"], rec["source_review_id"]),
    ).fetchone()
    if existing is None:
        alias_hit = con.execute(
            "SELECT * FROM reviews WHERE aliases LIKE ?", (f'%"{rec["origin"]}:{rec["source_review_id"]}"%',)
        ).fetchone()
        existing = alias_hit or find_fuzzy(con, rec)
        if existing is not None:
            return _merge(con, existing, rec, ts)
        con.execute(
            """INSERT INTO reviews (id,source_platform,source_review_id,origin,aliases,property,
               reviewer_display_name,stay_month,rating_out_of_5,title,text,host_reply,review_date,
               language,hidden,featured,imported_at,updated_at)
               VALUES (?,?,?,?,'[]',?,?,?,?,?,?,?,?,?,0,0,?,?)""",
            (rec["id"], rec["source_platform"], rec["source_review_id"], rec["origin"], rec["property"],
             rec["reviewer_display_name"], rec["stay_month"], rec["rating_out_of_5"], rec["title"],
             rec["text"], rec["host_reply"], rec["review_date"], rec["language"], ts, ts),
        )
        return "new"
    return _merge(con, existing, rec, ts)


_CONTENT = ("reviewer_display_name", "stay_month", "rating_out_of_5", "title", "text",
            "host_reply", "review_date", "language")


def _merge(con, existing, rec: dict, ts: str) -> str:
    aliases = set(json.loads(existing["aliases"] or "[]"))
    mine = f'{rec["origin"]}:{rec["source_review_id"]}'
    same_row = existing["source_review_id"] == rec["source_review_id"] and existing["origin"] == rec["origin"]
    if not same_row:
        aliases.add(mine)
    win = SOURCE_PRIORITY.get(rec["origin"], 0) >= SOURCE_PRIORITY.get(existing["origin"], 0)
    updates = {}
    for k in _CONTENT:
        new, old = rec.get(k), existing[k]
        if win and new not in (None, "") and new != old:
            # a longer name ("Lauren M.") beats a bare first name, never the reverse
            if k == "reviewer_display_name" and old and (len(new) < len(old) or new in ("Guest", "Anonymous")):
                continue
            updates[k] = new
        elif not old and new not in (None, ""):
            updates[k] = new  # fill gaps from any source
        elif k == "reviewer_display_name" and old in ("Guest", "Anonymous") and new not in (None, "", "Guest", "Anonymous"):
            updates[k] = new  # a real name from any source beats "Guest"
    if win and not same_row and rec["origin"] != existing["origin"]:
        # promote the authoritative source's identity, keep old one as an alias
        aliases.add(f'{existing["origin"]}:{existing["source_review_id"]}')
        aliases.discard(mine)
        updates["origin"] = rec["origin"]
        updates["source_review_id"] = rec["source_review_id"]
    if aliases != set(json.loads(existing["aliases"] or "[]")):
        updates["aliases"] = json.dumps(sorted(aliases))
    if not updates:
        return "unchanged"
    updates["updated_at"] = ts
    cols = ", ".join(f"{k}=?" for k in updates)
    con.execute(f"UPDATE reviews SET {cols} WHERE id=?", (*updates.values(), existing["id"]))
    return "merged" if not same_row else "updated"


# --------------------------------------------------------------- overrides ---

EDITABLE = ("reviewer_display_name", "rating_out_of_5", "title", "text", "host_reply", "stay_month", "property")


def load_overrides() -> dict:
    """data/overrides.json: {"hidden": [ids], "featured": [ids], "edits": {id: {field: value}}}.
    Kept separate from the DB so hide/feature/edit survive any rebuild and show up in git history."""
    if OVERRIDES_PATH.exists():
        ov = json.loads(OVERRIDES_PATH.read_text(encoding="utf-8"))
    else:
        ov = {}
    return {"hidden": ov.get("hidden", []), "featured": ov.get("featured", []), "edits": ov.get("edits", {})}


def apply_overrides(con) -> None:
    ov = load_overrides()
    con.execute("UPDATE reviews SET hidden=0, featured=0")
    for rid in ov["hidden"]:
        con.execute("UPDATE reviews SET hidden=1 WHERE id=?", (rid,))
    for rid in ov["featured"]:
        con.execute("UPDATE reviews SET featured=1 WHERE id=?", (rid,))
    for rid, fields in ov["edits"].items():
        safe = {k: (scrub(v) if k in ("title", "text", "host_reply") else display_name(v) if k == "reviewer_display_name" else v)
                for k, v in fields.items() if k in EDITABLE}
        if safe:
            con.execute(f"UPDATE reviews SET {', '.join(f'{k}=?' for k in safe)} WHERE id=?", (*safe.values(), rid))
    con.commit()


def save_overrides(ov: dict) -> None:
    out = {"hidden": sorted(set(ov.get("hidden", []))), "featured": sorted(set(ov.get("featured", []))),
           "edits": ov.get("edits", {})}
    OVERRIDES_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
