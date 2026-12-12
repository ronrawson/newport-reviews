# Grok Bot handoff: Newport Retreat reviews system

You (Grok Bot's Newport Retreat agent) now operate the self-hosted reviews system that replaced Revyoos on newportretreat.com. This file has everything needed. The **GitHub repo is the source of truth**; ignore any older local copies (e.g. `C:\Newport Retreat Pipeline\newport-reviews`).

## 1. What it is

| Piece | Where |
|---|---|
| Code, data, workflow | https://github.com/ronrawson/newport-reviews (public, GitHub Free, account `ronrawson`) |
| Live widget + JSON (GitHub Pages) | https://ronrawson.github.io/newport-reviews/ (`widget.js`, `data/all.json`, `data/harbor.json`, `data/surf.json`) |
| Preview page | https://ronrawson.github.io/newport-reviews/preview.html |
| Admin page (hide/feature/edit/add, platform toggles) | https://ronrawson.github.io/newport-reviews/admin.html |
| Where it's embedded (live) | newportretreat.com `/guest-reviews` (both), `/harbor-lookout`, `/surf-casita`. Hostaway → Booking Website → Newport Retreat → Site editor |
| Rollback to Revyoos | `REVYOOS_RESTORE.md` (Revyoos not cancelled yet) |

Flow: Hostaway API (+ Revyoos snapshot, CSVs, manual entries, Google when approved) → `python -m reviews.sync` → `data/reviews.db` (SQLite) → `site/data/*.json` → GitHub Pages → widget on the site.

Properties: **Harbor Lookout** = Hostaway listing 440432 (`harbor`), **Surf Casita** = 440431 (`surf`).

## 2. Recommended operating model

**GitHub Actions keeps running the engine.** The workflow `.github/workflows/sync.yml` runs daily at 5:17 am PT (13:17 UTC), and also on every push to `data/overrides.json`, `data/manual_reviews.json`, `data/imports/**`, `config.json`, `site/**` or `reviews/**`. It commits the DB/JSON and redeploys Pages. Keep it this way because:
- it runs even when Ron's laptop or your VM is off,
- the live site's embed points at `ronrawson.github.io`, so publishing must go through GitHub regardless,
- the Hostaway keys already live in GitHub secrets.

**Grok Bot's job is to operate it:** watch runs, respond to alerts, hide/feature/edit reviews, trigger a sync on request, report counts, and import CSVs.

## 3. One-time setup for Grok Bot

1. **GitHub access.** Ron creates a *fine-grained personal access token* at github.com → Settings → Developer settings → Fine-grained tokens:
   - Repository access: **Only `ronrawson/newport-reviews`**
   - Permissions: **Contents: Read and write**, **Actions: Read and write**, **Issues: Read and write**, Metadata: Read
   - Store it in Grok Bot's secret store as `GITHUB_TOKEN_NEWPORT_REVIEWS`. Never paste it into chat or commit it.
2. **Workspace.** `git clone https://github.com/ronrawson/newport-reviews.git` (use the token for pushes). Requires Python 3.10+; stdlib only (`pip install pytest` for tests).
3. **Hostaway keys.** Needed only to run a full sync on your own machine (§5). Already set as GitHub secrets `HOSTAWAY_ACCOUNT_ID` / `HOSTAWAY_API_KEY`. Locally, read them from `C:\Newport Retreat Pipeline\.env`. Never commit them.
4. **Alerts.** The workflow opens a GitHub issue (title starts "New …-star …" or "Newport reviews sync FAILED") when a sync fails or a review under 5 stars from the last 21 days arrives. Watch the repo's issues (or Ron's GitHub notification emails).
5. Optional: add GitHub secrets `GMAIL_USER`, `GMAIL_APP_PASSWORD`, `ALERT_EMAIL` to get direct email alerts.

## 4. Routine tasks (exact commands)

All from a fresh `git pull` of the repo.

| Task | How |
|---|---|
| **Sync now** | `POST https://api.github.com/repos/ronrawson/newport-reviews/actions/workflows/sync.yml/dispatches` body `{"ref":"main","inputs":{"mode":"full"}}` (or `gh workflow run sync.yml -f mode=full`) |
| **Check last run** | `gh run list -w sync.yml -L 3`, then `gh run view <id> --log` and look for `hostaway: N guest reviews` and `run ok` |
| **Counts per property/platform** | `python -m reviews.admin counts` |
| **Find a review id** | `python -m reviews.admin find <words or name>` |
| **Hide / unhide** | `python -m reviews.admin hide <id>` / `unhide <id>`, then commit + push `data/overrides.json` |
| **Feature (pin to top)** | `python -m reviews.admin feature <id>` / `unfeature <id>`, then commit + push |
| **Edit text/name/rating** | add to `data/overrides.json` → `"edits": {"<id>": {"text": "…"}}` (allowed fields: reviewer_display_name, rating_out_of_5, title, text, host_reply, stay_month, property), then push |
| **Add a one-off review** (e.g. a direct guest's email) | append to `data/manual_reviews.json`: `{"id":"m<unix-ms>","platform":"direct","property":"harbor","name":"First L.","rating":5,"date":"YYYY-MM-DD","text":"…","host_reply":""}`, then push |
| **CSV import** (Vrbo etc.) | drop a `.csv` in `data/imports/` with columns `date, platform, property, reviewer first name, rating, text, host reply` (see `TEMPLATE.csv.example`), then push |
| **Turn a platform off/on** | `config.json` → `platforms_enabled.<platform>` true/false, then push |
| **Show/hide platform labels** | `config.json` → `display.show_platform` (currently **false**, Ron's decision) |
| **Run tests** | `python -m pytest -q tests` |

Every push to those paths redeploys the site within about a minute. Verify with `https://ronrawson.github.io/newport-reviews/data/all.json` (`generated` timestamp, `stats.count`).

## 5. Option B: run the sync on Grok Bot's computer instead

Only if Ron wants the daily job off GitHub. Publishing still goes through GitHub.
1. In `.github/workflows/sync.yml`, delete the `schedule:` block (keep `workflow_dispatch` and `push`).
2. Schedule a daily Grok Bot job (e.g. 5:17 am PT): `git pull` → set env `HOSTAWAY_ACCOUNT_ID`, `HOSTAWAY_API_KEY` → `python -m reviews.sync --trigger grokbot` → if `data/last_alerts.json` isn't `[]`, message Ron with each alert → `git add data/reviews.db data/admin_reviews.json data/last_alerts.json site/data && git commit -m "sync (grokbot)" && git push`.
3. The push triggers the workflow, which redeploys Pages (export-only, no Hostaway call).
4. Trade-off: if the machine is asleep, the day's sync is skipped.

## 6. Rules (do not break)

- **Hostaway and Google are read-only.** Never write to them.
- **Privacy:** show guest first name + last initial only, and never emails, phone numbers, or booking IDs. `reviews/core.py` enforces this; don't bypass it.
- **Airbnb / attribution:** Ron chose to show all reviews (including Airbnb) **without** platform labels. Airbnb's terms restrict reusing its content off-platform, and hiding the label doesn't change that. Don't change this setting without Ron.
- **Live site:** don't edit newportretreat.com or cancel Revyoos without Ron's explicit OK. Rollback steps are in `REVYOOS_RESTORE.md`.
- **Public repo:** everything in the repo is public, including hidden reviews in `data/`. Never commit secrets.
- **Replies to guest reviews** (if drafting any): no "— Ron" sign-off.

## 7. Open items

- Google Business Profile API: check approval (Cloud Console → My Business Account Management API → Quotas; 0 = not approved). Once approved, add secrets `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REFRESH_TOKEN` (scope `business.manage`); the sync then pulls Google reviews automatically.
- Cancel Revyoos after about 1–2 weeks of stable running. Then delete the dead Revyoos embed on `/book-now`.
- Optional: show the 10 rating-only Booking.com/Vrbo reviews as cards (they currently only count toward the average).

## 8. Suggested Grok Bot jobs

- **Daily, 6:00 am PT:** check the latest `reviews-sync` run. If it failed, or there's an open alert issue, message Ron a one-paragraph summary with the review text and a suggested reply (no "— Ron").
- **Weekly, Monday:** post counts (`python -m reviews.admin counts`), new reviews this week, and any under 5 stars.
