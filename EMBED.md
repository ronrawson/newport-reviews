# Install on newportretreat.com (Hostaway website builder)

Replace `YOUR-USER` with your GitHub username once Pages is live.

**Both properties** (Reviews page):
```html
<div data-nr-reviews data-property="both"></div>
<script src="https://YOUR-USER.github.io/newport-reviews/widget.js" defer></script>
```
**One property** (Harbor Lookout / Surf Casita pages): `data-property="harbor"` or `data-property="surf"`.

**Optional:** `data-platforms="google,booking,vrbo"` (e.g. to leave out Airbnb on one page), `data-page-size="6"`, `data-schema="off"`, `data-attribution="off"` (hide platform labels on just this embed).

## Steps (test on a hidden page first)
1. In Hostaway → Website → **Edit site**, go to **Pages** and add a new page called "reviews-test". Turn **Hide from navigation** on.
2. Drag an **HTML / Embed code** widget onto the page and paste the snippet above.
3. Click **Publish**, then open the page on desktop and phone and compare it with /guest-reviews (Revyoos).
4. When you're happy: on /guest-reviews and the two property pages, replace the Revyoos HTML widget with the matching snippet. Keep the old Revyoos code in a note in case you want to roll back.
5. Leave Revyoos active for a week or two after the swap, then cancel it.
