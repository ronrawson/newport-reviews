import json
from pathlib import Path

import pytest

from reviews import core
from reviews.core import display_name, record, scrub, to_five, upsert

SNAP = Path(__file__).resolve().parent.parent / "data" / "imports" / "revyoos_snapshot.json"


def test_display_name():
    assert display_name("lauren mcdivitt") == "Lauren M."
    assert display_name("Christine") == "Christine"
    assert display_name("Ken D.") == "Ken D."
    assert display_name("") == "Guest"
    assert display_name("bob@x.com") == "Guest"


def test_scrub_privacy():
    t = scrub("Call 949-555-1212 or a@b.com, code HMABC12345 thanks")
    assert "949" not in t and "a@b.com" not in t and "HMABC12345" not in t
    assert scrub("There are no comments available for this review") == ""


def test_rating_scales():
    assert to_five(10, 10) == 5.0
    assert to_five(9, 10) == 4.5
    assert to_five(4, 5) == 4.0


def _rec(**kw):
    base = dict(platform="airbnb", source_review_id="x1", origin="revyoos", property="harbor", name="Jane",
                rating=5.0, text="Wonderful stay, the rooftop view was amazing and everything was spotless.",
                review_date="2026-06-01")
    base.update(kw)
    return record(**base)


def test_exact_and_fuzzy_dedupe(tmp_path):
    con = core.connect(tmp_path / "t.db")
    assert upsert(con, _rec()) == "new"
    assert upsert(con, _rec()) == "unchanged"
    # same review arriving from Hostaway with its own id, full name and a slightly later date
    ha = _rec(source_review_id="ha99", origin="hostaway", name="Jane Smith", review_date="2026-06-03",
              text="Wonderful stay, the rooftop view was amazing and everything was spotless!")
    assert upsert(con, ha) == "merged"
    row = con.execute("SELECT * FROM reviews").fetchall()
    assert len(row) == 1 and row[0]["origin"] == "hostaway" and row[0]["reviewer_display_name"] == "Jane S."
    # next day's sync finds it by its promoted id, no duplicate
    assert upsert(con, ha) == "unchanged"
    # the old snapshot re-imported must not resurrect a duplicate
    assert upsert(con, _rec()) in ("unchanged", "merged")
    assert con.execute("SELECT count(*) FROM reviews").fetchone()[0] == 1


def test_different_guests_same_placeholder_not_merged(tmp_path):
    con = core.connect(tmp_path / "t.db")
    upsert(con, _rec(source_review_id="a", name="Gilles", text="There are no comments available for this review"))
    upsert(con, _rec(source_review_id="b", name="Roxanne", text="There are no comments available for this review"))
    assert con.execute("SELECT count(*) FROM reviews").fetchone()[0] == 2


def test_different_guests_similar_text_not_merged(tmp_path):
    con = core.connect(tmp_path / "t.db")
    upsert(con, _rec(source_review_id="a", name="Amy", text="Great place! Highly recommend."))
    upsert(con, _rec(source_review_id="b", name="Bob", text="Great place! Highly recommend."))
    assert con.execute("SELECT count(*) FROM reviews").fetchone()[0] == 2


@pytest.mark.skipif(not SNAP.exists(), reason="no snapshot")
def test_simulated_hostaway_over_snapshot(tmp_path):
    """Every Airbnb/Booking/Vrbo review re-arriving via Hostaway must merge, not duplicate."""
    from reviews.sources import revyoos_snapshot
    con = core.connect(tmp_path / "t.db")
    recs = revyoos_snapshot({}, lambda m: None, SNAP)
    for r in recs:
        upsert(con, r)
    before = con.execute("SELECT count(*) FROM reviews").fetchone()[0]
    assert before == len(recs)
    statuses = []
    for i, r in enumerate(recs):
        if r["source_platform"] not in ("airbnb", "booking", "vrbo") or not r["text"]:
            continue
        ha = dict(r, origin="hostaway", source_review_id=f"ha{i}", id=core.make_id(r["source_platform"], f"ha{i}"),
                  reviewer_display_name=r["reviewer_display_name"].split(" ")[0] + " Q.")
        statuses.append(upsert(con, ha))
    assert statuses and all(s == "merged" for s in statuses), {s: statuses.count(s) for s in set(statuses)}
    assert con.execute("SELECT count(*) FROM reviews").fetchone()[0] == before
