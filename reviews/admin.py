"""Command-line admin (the browser admin page does the same thing through GitHub).

    python -m reviews.admin find "rooftop"          # search by text/name, shows ids
    python -m reviews.admin hide 1a2b3c4d5e6f
    python -m reviews.admin unhide 1a2b3c4d5e6f
    python -m reviews.admin feature 1a2b3c4d5e6f
    python -m reviews.admin unfeature 1a2b3c4d5e6f
    python -m reviews.admin counts
Then run `python -m reviews.sync --export-only` (or push; the workflow rebuilds).
"""
import sys

from .core import connect, load_overrides, save_overrides
from .sync import counts_table


def main(argv=None):
    a = argv if argv is not None else sys.argv[1:]
    if not a:
        print(__doc__)
        return
    cmd, *rest = a
    con = connect()
    if cmd == "counts":
        print(counts_table(con))
        return
    if cmd == "find":
        q = f"%{' '.join(rest)}%"
        for r in con.execute("""SELECT id, property, source_platform, review_date, reviewer_display_name,
                rating_out_of_5, hidden, featured, substr(text,1,90) t FROM reviews
                WHERE text LIKE ? OR reviewer_display_name LIKE ? ORDER BY review_date DESC LIMIT 40""", (q, q)):
            flags = ("H" if r["hidden"] else "-") + ("F" if r["featured"] else "-")
            print(f"{r['id']} {flags} {r['property']:6} {r['source_platform']:7} {r['review_date']} "
                  f"{r['rating_out_of_5']} {r['reviewer_display_name']}: {r['t']}")
        return
    ov = load_overrides()
    key = {"hide": ("hidden", True), "unhide": ("hidden", False),
           "feature": ("featured", True), "unfeature": ("featured", False)}.get(cmd)
    if not key or not rest:
        print(__doc__)
        return
    field, on = key
    for rid in rest:
        if not con.execute("SELECT 1 FROM reviews WHERE id=?", (rid,)).fetchone():
            print(f"unknown id {rid}")
            continue
        s = set(ov[field])
        s.add(rid) if on else s.discard(rid)
        ov[field] = sorted(s)
        print(f"{cmd}: {rid}")
    save_overrides(ov)


if __name__ == "__main__":
    main()
