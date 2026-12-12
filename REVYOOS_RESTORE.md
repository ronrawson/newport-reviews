# Restoring the Revyoos widgets (rollback)

Replaced on 2026-12-12. To roll back, open Hostaway → Booking Website → Newport Retreat → **Site editor**, select the reviews HTML block on each page → **Manage HTML**, paste the original code below, click **Update**, then **Republish**.

## /guest-reviews (Reviews page)
Original:
```html
<div class="nr-reviews-feed">
  <h2 class="nr-rv-title">All Harbor Lookout Reviews</h2>
  <script defer="" type="application/javascript" src="https://www.revyoos.com/js/widgetBuilder.js" data-revyoos-widget="eyJwIjoiNjVlMGZlNDEzNzU5YzkwN2EzZWQzZmVlIn0="></script>
  <h2 class="nr-rv-title">All Surf Casita Reviews</h2>
  <script defer="" type="application/javascript" src="https://www.revyoos.com/js/widgetBuilder.js" data-revyoos-widget="eyJwIjoiNjVlMGZkNDA5MDIxY2MwNzg4Y2EwMmM5In0="></script>
</div>
```
New:
```html
<div class="nr-reviews-feed">
  <h2 class="nr-rv-title">All Guest Reviews</h2>
  <div data-nr-reviews data-property="both"></div>
  <script src="https://ronrawson.github.io/newport-reviews/widget.js" defer></script>
</div>
```

## /harbor-lookout ("Guest Stories from Harbor Lookout")
Original:
```html
<div class="nr-reviews-feed" style="max-height:820px;overflow-y:auto;padding-right:6px;">
  <div data-revyoos-widget-attr="" data-revyoos-widget-id="65e0fe413759c907a3ed3fee" data-revyoos-widget-target="property"></div>
  <script defer="" type="application/javascript" src="https://www.revyoos.com/js/widgetBuilder.js" data-revyoos-widget="eyJwIjoiNjVlMGZlNDEzNzU5YzkwN2EzZWQzZmVlIn0="></script>
</div>
```
New: same as the Reviews page, without the heading and with `data-property="harbor"`.

## /surf-casita ("Guest Stories from Surf Casita")
Original:
```html
<div class="nr-reviews-feed" style="max-height:820px;overflow-y:auto;padding-right:6px;">
  <div data-revyoos-widget-attr="" data-revyoos-widget-id="65e0fd409021cc0788ca02c9" data-revyoos-widget-target="property"></div>
  <script defer="" type="application/javascript" src="https://www.revyoos.com/js/widgetBuilder.js" data-revyoos-widget="eyJwIjoiNjVlMGZkNDA5MDIxY2MwNzg4Y2EwMmM5In0="></script>
</div>
```
New: same as the Reviews page, without the heading and with `data-property="surf"`.

## /book-now
Has an old Revyoos embed (`<div class="revyoos-embed-widget" data-revyoos-embed="eyJnIjoiNmE3NzY5MDkwOTU0NjJiZDVlMzQ5Y2I5In0="></div>`) with no loader script. It shows nothing, so it was left alone. It can be deleted after Revyoos is cancelled.
