# Newport Retreat reviews (Revyoos replacement)

A daily job pulls guest reviews for **Harbor Lookout** (Hostaway listing 440432) and **Surf Casita** (440431), stores them in `data/reviews.db` (SQLite), and publishes the JSON and the widget to GitHub Pages. The widget on newportretreat.com reads those JSON files.

```
Hostaway API ─┐                              site/data/harbor.json  ┐
Google GBP  ──┼─► reviews.sync ─► reviews.db ─► site/data/surf.json   ├─► widget.js on newportretreat.com
CSV imports ──┤   (dedupe, privacy scrub,      site/data/all.json    ┘
Admin edits ──┘    hide/feature)               data/admin_reviews.json (admin page only)
```

## 0. One-time GitHub setup

1. Create a new repo `newport-reviews` (Private needs GitHub Pro for Pages; see the note at the bottom) and upload this folder.
2. Move `github-workflow-sync.yml` to `.github/workflows/sync.yml` (on GitHub: *Add file → Create new file*, type that path, and paste the contents).
3. Go to Settings → Pages → Source: **GitHub Actions**.
4. Add the secrets below, then run Actions → *reviews-sync* → *Run workflow*. The first Hostaway run merges into the Revyoos snapshot, so you won't see duplicates or alerts. Check the log line `hostaway: raw (platform, rating) counts` to confirm the rating scale.

## 1. Keys to add (GitHub repo → Settings → Secrets and variables → Actions)

| Secret | Where it comes from | Needed? |
|---|---|---|
| `HOSTAWAY_ACCOUNT_ID` | Hostaway → Settings → Hostaway API → Account ID (68368). The same value as in your pipeline `.env`. | Yes |
| `HOSTAWAY_API_KEY` | The API secret from the same page (also in `.env`). Read-only use: only `GET /v1/reviews`. | Yes |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REFRESH_TOKEN` | Google Cloud OAuth client + a refresh token for the Google account that manages both Business Profiles (scope `https://www.googleapis.com/auth/business.manage`). | When approved (see below) |
| `GMAIL_USER`, `GMAIL_APP_PASSWORD`, `ALERT_EMAIL` | Optional. Sends alert emails directly. Without them, alerts arrive as GitHub issue emails. | Optional |

**Is Google Business Profile API access approved?** In Google Cloud Console, open *APIs & Services → My Business Account Management API → Quotas*. If "Requests per minute" is **0**, the project is not approved yet. Apply at https://developers.google.com/my-business/content/prereqs (form: "GBP API access request"), then enable *My Business Account Management API*, *My Business Business Information API* and *Google My Business API*. Until then, Google reviews come from the Revyoos snapshot, and any new ones from a CSV. The sync finds each property's location automatically from its Place ID.

## 2. Run a sync

- **Automatic:** daily at 5:17 am Pacific.
- **Now:** the **Sync now** button on `admin.html`, or GitHub → Actions → *reviews-sync* → *Run workflow*.
- **Locally:** `python -m reviews.sync` (needs the env vars above); `python -m reviews.sync --export-only` rebuilds the JSON only.
- **Alerts:** you're notified only when a sync fails (failed run plus an issue) or when a review under 5 stars from the last 21 days arrives. Each run is logged in the `runs` table and in the Actions history.
- **Counts:** `python -m reviews.admin counts`

## 3. Hide, feature, edit or add a review

Open `https://<you>.github.io/newport-reviews/admin.html`, enter the repo and a fine-grained token (this repo only; *Contents: read/write*, *Actions: read/write*), and click **Connect**.
- **Hide / Feature** toggles per review. Featured reviews are pinned to the top.
- **Edit** fixes a name, rating or text. **+ Add review** creates a one-off (e.g. direct-guest) review.
- **Platforms** toggles control which platforms show on the site (Airbnb can be switched off with one click).
- **Show which platform each review came from** is currently **off** (`config.json → display.show_platform`). The widget then shows no platform badges, labels or filter, the public JSON leaves out the platform field, and one neutral line explains that the reviews come from the booking sites guests used. Note: hiding the label doesn't change the platforms' terms on reusing their content.
- Click **Save & publish**. It commits `data/overrides.json` / `data/manual_reviews.json` / `config.json`, and the site updates about a minute later.

Command-line equivalent: `python -m reviews.admin find rooftop` → `python -m reviews.admin hide <id>` → commit and push.

## 4. CSV import (Vrbo or anything Hostaway doesn't sync)

Drop a `.csv` in `data/imports/` (see `data/imports/TEMPLATE.csv.example`) and push. Columns: `date, platform, property, reviewer first name, rating, text, host reply` (optional: `rating_scale`, `title`, `stay_month`, `id`). Booking.com 10-point ratings are converted automatically.

## Rules the code enforces

- Guest names are always shown as first name + last initial. Emails, phone numbers and booking codes are stripped from review text. Hostaway's private feedback is never read.
- Duplicates are removed by `platform + source id`, with a fuzzy fallback (same property, platform and first name, dates within 10 days, ~85% text match). The authoritative source (Hostaway or Google) wins over the Revyoos snapshot and CSVs.
- Hostaway and Google are only read from, never written to.
- **Airbnb:** its Terms restrict reusing its content off-platform. Airbnb is shown by default (as on Revyoos today) and can be switched off on the admin page.
- Schema.org `LodgingBusiness` + `AggregateRating` is added, but Google treats self-hosted reviews as self-serving, so don't expect star rich results.
- **Repo visibility:** with a public repo, hidden reviews are still readable in `data/`. A private repo requires GitHub Pro for Pages.
