/*! Newport Retreat reviews widget — self-hosted Revyoos replacement.
 * Embed:
 *   <div data-nr-reviews data-property="both"></div>
 *   <script src="https://YOUR-USER.github.io/newport-reviews/widget.js" defer></script>
 * Options (data-* on the div):
 *   data-property   harbor | surf | both        (default both)
 *   data-platforms  airbnb,google,booking,vrbo,direct   (default: all published)
 *   data-page-size  cards before "Load more"    (default 6)
 *   data-schema     "off" to skip schema.org JSON-LD
 *   data-accent     CSS colour for buttons/links (default #0F639D)
 */
(function () {
  "use strict";
  var SCRIPT = document.currentScript;
  var BASE = SCRIPT ? SCRIPT.src.replace(/[^/]*$/, "") : "./";

  var PLATFORM = {
    airbnb: { label: "Airbnb", color: "#E0565B" },
    google: { label: "Google", color: "#4285F4" },
    booking: { label: "Booking.com", color: "#1A4FA0" },
    vrbo: { label: "Vrbo", color: "#1F5FDB" },
    direct: { label: "Direct", color: "#0E2A3F" }
  };
  var PROP = { harbor: "Harbor Lookout", surf: "Surf Casita" };
  var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

  var CSS = [
    ":host{display:block;--nr-ink:#0E2A3F;--nr-muted:#5C6B78;--nr-line:#E4E8EC;--nr-bg:#fff;--nr-soft:#F6F8FA;--nr-star:#C9A227;",
    "--nr-accent:#0F639D;--nr-serif:'Playfair Display',Georgia,'Times New Roman',serif;--nr-sans:Inter,'Source Sans Pro',system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;",
    "font-family:var(--nr-sans);color:var(--nr-ink);-webkit-font-smoothing:antialiased;contain:layout style}",
    "*{box-sizing:border-box}",
    ".hd{display:grid;gap:20px;padding:4px 0 24px;border-bottom:1px solid var(--nr-line);min-height:96px}",
    "@media(min-width:760px){.hd{grid-template-columns:auto 1fr;align-items:center;gap:40px;min-height:96px}}",
    ".score{display:flex;align-items:center;gap:16px}",
    ".avg{font-family:var(--nr-serif);font-size:56px;line-height:1;font-weight:500;letter-spacing:-.01em}",
    ".sub{font-size:14px;color:var(--nr-muted);margin-top:6px}",
    ".stars{display:inline-flex;gap:2px;color:var(--nr-star)}.stars svg{width:16px;height:16px}.big svg{width:20px;height:20px}",
    ".badges{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}",
    "@media(min-width:560px){.badges{display:flex;flex-wrap:wrap;gap:10px}}",
    ".badge{display:flex;align-items:center;gap:10px;padding:10px 14px;border:1px solid var(--nr-line);border-radius:12px;background:var(--nr-bg);",
    "font:inherit;color:inherit;cursor:pointer;text-align:left;transition:border-color .15s,box-shadow .15s;min-width:0}",
    "@media(min-width:560px){.badge{min-width:132px}}",
    ".badge:hover{border-color:#C5CED6}.badge[aria-pressed=true]{border-color:var(--nr-ink);box-shadow:0 0 0 1px var(--nr-ink)}",
    ".reset{font:inherit;font-size:13px;font-weight:600;color:var(--nr-accent);background:none;border:0;padding:0;cursor:pointer}",
    ".showing{font-size:13px;color:var(--nr-muted);display:flex;gap:10px;align-items:center}",
    ".lg{display:none}@media(min-width:560px){.lg{display:inline}}",
    ".dot{width:8px;height:8px;border-radius:50%;flex:none}",
    ".bname{font-size:13px;font-weight:600;line-height:1.2}.bmeta{font-size:12px;color:var(--nr-muted);line-height:1.3}",
    ".bar{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px;padding:18px 0}",
    ".chips{display:flex;flex-wrap:wrap;gap:8px}",
    ".chip{font:inherit;font-size:13px;padding:7px 14px;border-radius:999px;border:1px solid var(--nr-line);background:var(--nr-bg);color:var(--nr-ink);cursor:pointer}",
    ".chip[aria-pressed=true]{background:var(--nr-ink);border-color:var(--nr-ink);color:#fff}",
    "select{font:inherit;font-size:13px;padding:7px 30px 7px 12px;border-radius:999px;border:1px solid var(--nr-line);background:var(--nr-bg) url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='6'%3E%3Cpath d='M1 1l4 4 4-4' fill='none' stroke='%230E2A3F' stroke-width='1.5'/%3E%3C/svg%3E\") no-repeat right 12px center;-webkit-appearance:none;appearance:none;color:var(--nr-ink);cursor:pointer}",
    ".grid{display:grid;gap:16px;grid-template-columns:1fr}",
    "@media(min-width:760px){.grid{grid-template-columns:repeat(2,1fr)}}",
    "@media(min-width:1100px){.grid{grid-template-columns:repeat(3,1fr)}}",
    ".card{background:var(--nr-bg);border:1px solid var(--nr-line);border-radius:14px;padding:22px 22px 20px;display:flex;flex-direction:column;gap:12px;min-height:236px}",
    ".card.feat{border-color:#D9C98B;background:linear-gradient(180deg,#FFFDF6,#fff 60%)}",
    ".top{display:flex;justify-content:space-between;align-items:flex-start;gap:12px}",
    ".who{font-weight:600;font-size:15px;line-height:1.25}.when{font-size:12.5px;color:var(--nr-muted);margin-top:3px}",
    ".src{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:600;white-space:nowrap;padding:4px 9px;border-radius:999px;background:var(--nr-soft)}",
    ".tags{display:flex;gap:8px;align-items:center;flex-wrap:wrap;font-size:12px;color:var(--nr-muted)}",
    ".pin{font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:#8A6D10;font-weight:600}",
    ".ttl{font-family:var(--nr-serif);font-size:17px;font-weight:500;margin:0}",
    ".txt{font-size:14.5px;line-height:1.6;margin:0;white-space:pre-line;overflow-wrap:anywhere}",
    ".clamp{display:-webkit-box;-webkit-line-clamp:5;-webkit-box-orient:vertical;overflow:hidden}",
    ".reply{border-left:2px solid var(--nr-line);padding:2px 0 2px 12px;font-size:13.5px;line-height:1.55;color:#33434F}",
    ".reply b{display:block;font-size:11.5px;letter-spacing:.06em;text-transform:uppercase;color:var(--nr-muted);font-weight:600;margin-bottom:4px}",
    ".reply .clamp{-webkit-line-clamp:3}",
    ".more{font:inherit;font-size:13px;font-weight:600;color:var(--nr-accent);background:none;border:0;padding:0;cursor:pointer;align-self:flex-start;margin-top:auto}",
    ".more:hover{text-decoration:underline}",
    ".foot{display:flex;justify-content:center;padding:28px 0 8px}",
    ".load{font:inherit;font-size:14px;font-weight:600;padding:12px 28px;border-radius:999px;border:1px solid var(--nr-ink);background:var(--nr-bg);color:var(--nr-ink);cursor:pointer}",
    ".load:hover{background:var(--nr-ink);color:#fff}",
    ".empty{padding:40px 0;text-align:center;color:var(--nr-muted);font-size:14px}",
    ".sk{background:linear-gradient(90deg,#F1F4F6 25%,#E8ECEF 50%,#F1F4F6 75%);background-size:200% 100%;animation:sh 1.4s infinite;border-radius:8px}",
    "@keyframes sh{to{background-position:-200% 0}}",
    "@media(prefers-reduced-motion:reduce){.sk{animation:none}}",
    "button:focus-visible,select:focus-visible{outline:2px solid var(--nr-accent);outline-offset:2px}",
    ".sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}"
  ].join("");

  var STAR = '<svg viewBox="0 0 20 20" aria-hidden="true"><path fill="currentColor" d="M10 1.6l2.6 5.3 5.8.8-4.2 4.1 1 5.8L10 14.9l-5.2 2.7 1-5.8L1.6 7.7l5.8-.8z"/></svg>';
  var HALF = '<svg viewBox="0 0 20 20" aria-hidden="true"><defs><linearGradient id="h"><stop offset="50%" stop-color="currentColor"/><stop offset="50%" stop-color="#E1E5E9"/></linearGradient></defs><path fill="url(#h)" d="M10 1.6l2.6 5.3 5.8.8-4.2 4.1 1 5.8L10 14.9l-5.2 2.7 1-5.8L1.6 7.7l5.8-.8z"/></svg>';
  var EMPTY = '<svg viewBox="0 0 20 20" aria-hidden="true"><path fill="#E1E5E9" d="M10 1.6l2.6 5.3 5.8.8-4.2 4.1 1 5.8L10 14.9l-5.2 2.7 1-5.8L1.6 7.7l5.8-.8z"/></svg>';

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function stars(r, big) {
    var h = "";
    for (var i = 1; i <= 5; i++) h += r >= i - 0.25 ? STAR : r >= i - 0.75 ? HALF : EMPTY;
    return '<span class="stars' + (big ? " big" : "") + '" role="img" aria-label="' + r + ' out of 5 stars">' + h + "</span>";
  }
  function month(ym) {
    if (!ym) return "";
    var p = ym.split("-");
    return MONTHS[+p[1] - 1] + " " + p[0];
  }
  function fmt(n) { return n == null ? "–" : (Math.round(n * 100) / 100).toFixed(2); }

  function stats(list) {
    var by = {}, sum = 0, n = 0;
    list.forEach(function (r) {
      var b = by[r.source_platform] || (by[r.source_platform] = { count: 0, sum: 0, n: 0 });
      b.count++;
      if (r.rating_out_of_5 != null) { b.sum += r.rating_out_of_5; b.n++; sum += r.rating_out_of_5; n++; }
    });
    Object.keys(by).forEach(function (k) { by[k].average = by[k].n ? by[k].sum / by[k].n : null; });
    return { count: list.length, average: n ? sum / n : null, platforms: by };
  }

  function schema(host, data, st, business) {
    if (host.getAttribute("data-schema") === "off" || !st.count) return;
    var prop = data.property;
    var props = (business && business.properties) || {};
    var b = business || {};
    var ld = {
      "@context": "https://schema.org",
      "@type": "LodgingBusiness",
      name: prop === "all" ? b.name || "Newport Retreat" : (b.name || "Newport Retreat") + " – " + PROP[prop],
      url: prop !== "all" && props[prop] ? props[prop].url : b.url,
      telephone: b.telephone,
      address: b.street ? { "@type": "PostalAddress", streetAddress: b.street, addressLocality: b.city,
        addressRegion: b.region, postalCode: b.postal, addressCountry: b.country } : undefined,
      aggregateRating: { "@type": "AggregateRating", ratingValue: fmt(st.average), reviewCount: st.count, bestRating: 5, worstRating: 1 }
    };
    var s = document.createElement("script");
    s.type = "application/ld+json";
    s.setAttribute("data-nr-schema", prop);
    s.textContent = JSON.stringify(ld);
    if (!document.querySelector('script[data-nr-schema="' + prop + '"]')) document.head.appendChild(s);
  }

  function skeleton(root, size) {
    var cards = "";
    for (var i = 0; i < size; i++) {
      cards += '<div class="card" aria-hidden="true"><div class="sk" style="width:40%;height:14px"></div>' +
        '<div class="sk" style="width:30%;height:12px"></div><div class="sk" style="height:12px"></div>' +
        '<div class="sk" style="height:12px"></div><div class="sk" style="width:70%;height:12px"></div></div>';
    }
    root.innerHTML = '<div class="hd"><div class="score"><div class="sk" style="width:110px;height:56px"></div>' +
      '<div><div class="sk" style="width:110px;height:18px"></div><div class="sk" style="width:150px;height:12px;margin-top:10px"></div></div></div>' +
      '<div class="badges"><div class="sk" style="width:140px;height:52px;border-radius:12px"></div><div class="sk" style="width:140px;height:52px;border-radius:12px"></div></div></div>' +
      '<div class="bar"><div class="sk" style="width:260px;height:32px;border-radius:999px"></div></div><div class="grid">' + cards + "</div>";
  }

  function mount(host) {
    if (host.__nr) return;
    host.__nr = true;
    var prop = (host.getAttribute("data-property") || "both").toLowerCase();
    var file = prop === "harbor" || prop === "surf" ? prop : "all";
    var allow = (host.getAttribute("data-platforms") || "").toLowerCase().split(/[\s,]+/).filter(Boolean);
    var size = parseInt(host.getAttribute("data-page-size"), 10) || 6;
    var box0AttrOff = false;
    if ((host.getAttribute("data-attribution") || "").toLowerCase() === "off") box0AttrOff = true;
    var root = host.attachShadow ? host.attachShadow({ mode: "open" }) : host;
    var style = document.createElement("style");
    style.textContent = CSS + (host.getAttribute("data-accent") ? ":host{--nr-accent:" + host.getAttribute("data-accent") + "}" : "");
    root.appendChild(style);
    var box = document.createElement("div");
    box.__attrOff = box0AttrOff;
    root.appendChild(box);
    skeleton(box, size);

    var state = { platform: "all", rating: "all", shown: size };

    Promise.all([
      fetch(BASE + "data/" + file + ".json", { cache: "no-cache" }).then(function (r) { return r.json(); }),
      fetch(BASE + "data/business.json").then(function (r) { return r.json(); }).catch(function () { return null; })
    ]).then(function (res) {
      var data = res[0];
      var all = data.reviews.filter(function (r) { return !allow.length || allow.indexOf(r.source_platform) > -1; });
      var st = stats(all);
      schema(host, data, st, res[1]);
      var withText = all.filter(function (r) { return r.text; });
      withText.sort(function (a, b) {
        return (b.featured - a.featured) || (a.review_date < b.review_date ? 1 : a.review_date > b.review_date ? -1 : 0);
      });
      render(box, data, st, withText, state, size, prop === "both");
    }).catch(function (e) {
      box.innerHTML = '<div class="empty">Reviews are temporarily unavailable.</div>';
      if (window.console) console.warn("[nr-reviews]", e);
    });
  }

  function render(box, data, st, list, state, size, showProp) {
    var disp = data.display || {};
    var showSrc = disp.show_platform !== false && box.__attrOff !== true;
    var order = ["airbnb", "google", "booking", "vrbo", "direct"];
    var plats = showSrc ? order.filter(function (p) { return st.platforms[p]; }) : [];

    var badges = plats.map(function (p) {
      var s = st.platforms[p], m = PLATFORM[p];
      return '<button class="badge" data-p="' + p + '" aria-pressed="' + (state.platform === p) + '">' +
        '<span class="dot" style="background:' + m.color + '"></span><span><span class="bname">' + m.label +
        '</span><br><span class="bmeta">★ ' + fmt(s.average) + " · " + s.count + '<span class="lg"> review' + (s.count === 1 ? "" : "s") + "</span>" +
        "</span></span></button>";
    }).join("");

    var filtered = list.filter(function (r) {
      if (state.platform !== "all" && r.source_platform !== state.platform) return false;
      var x = r.rating_out_of_5;
      if (state.rating === "5" && !(x >= 4.75)) return false;
      if (state.rating === "4" && !(x >= 3.75 && x < 4.75)) return false;
      if (state.rating === "3" && !(x < 3.75)) return false;
      return true;
    });

    var cards = filtered.slice(0, state.shown).map(function (r) {
      var m = PLATFORM[r.source_platform] || PLATFORM.direct;
      var stay = r.stay_month ? "Stayed " + month(r.stay_month) : "";
      return '<article class="card' + (r.featured ? " feat" : "") + '">' +
        '<div class="top"><div><div class="who">' + esc(r.reviewer_display_name) + "</div>" +
        '<div class="when">' + esc(stay) + "</div></div>" +
        '' + (showSrc ? '<span class="src" style="color:' + m.color + '"><span class="dot" style="background:' + m.color + '"></span>' + m.label + "</span>" : "") + "</div>" +
        '<div class="tags">' + stars(r.rating_out_of_5 || 0) +
        (showProp ? "<span>· " + esc(PROP[r.property] || "") + "</span>" : "") +
        (r.featured ? '<span class="pin">Featured</span>' : "") + "</div>" +
        (r.title ? '<h3 class="ttl">' + esc(r.title) + "</h3>" : "") +
        '<p class="txt clamp">' + esc(r.text) + "</p>" +
        (r.host_reply ? '<div class="reply"><b>Response from the host</b><div class="clamp">' + esc(r.host_reply) + "</div></div>" : "") +
        '<button class="more" hidden aria-expanded="false">Read more</button></article>';
    }).join("");

    var showing = !showSrc ? '<div class="showing">' + esc(disp.source_note || "") + "</div>" : '<div class="showing">' + (state.platform === "all"
      ? "Showing all platforms"
      : "Showing " + PLATFORM[state.platform].label + ' only <button class="reset" data-p="all">Show all</button>') + "</div>";

    box.innerHTML =
      '<header class="hd"><div class="score"><div class="avg">' + fmt(st.average) + "</div><div>" + stars(st.average, true) +
      '<div class="sub">' + st.count.toLocaleString() + " guest reviews" +
      (data.property !== "all" ? " · " + esc(data.property_name) : "") + "</div></div></div>" +
      (showSrc ? '<div class="badges" role="group" aria-label="Ratings by platform. Select one to filter">' + badges + "</div>" : "") + "</header>" +
      '<div class="bar">' + showing +
      '<label><span class="sr">Filter by rating</span><select>' +
      [["all", "All ratings"], ["5", "5 stars"], ["4", "4 stars"], ["3", "3 stars & below"]].map(function (o) {
        return '<option value="' + o[0] + '"' + (state.rating === o[0] ? " selected" : "") + ">" + o[1] + "</option>";
      }).join("") + "</select></label></div>" +
      (cards ? '<div class="grid">' + cards + "</div>" : '<div class="empty">No reviews match these filters.</div>') +
      (filtered.length > state.shown ? '<div class="foot"><button class="load">Load more reviews</button></div>' : "");

    // "Read more" only where text or reply actually overflows
    box.querySelectorAll(".card").forEach(function (card) {
      var clamps = card.querySelectorAll(".clamp"), btn = card.querySelector(".more");
      var over = Array.prototype.some.call(clamps, function (c) { return c.scrollHeight > c.clientHeight + 2; });
      if (!over) return;
      btn.hidden = false;
      btn.onclick = function () {
        var open = btn.getAttribute("aria-expanded") === "true";
        clamps.forEach(function (c) { c.classList.toggle("clamp", open); });
        btn.setAttribute("aria-expanded", String(!open));
        btn.textContent = open ? "Read more" : "Show less";
      };
    });

    function rerender() { render(box, data, st, list, state, size, showProp); }
    box.querySelectorAll("[data-p]").forEach(function (b) {
      b.onclick = function () {
        var p = b.getAttribute("data-p");
        state.platform = state.platform === p && p !== "all" ? "all" : p;
        state.shown = size;
        rerender();
      };
    });
    box.querySelector("select").onchange = function (e) { state.rating = e.target.value; state.shown = size; rerender(); };
    var load = box.querySelector(".load");
    if (load) load.onclick = function () { state.shown += size; rerender(); };
  }

  function boot() { document.querySelectorAll("[data-nr-reviews]").forEach(mount); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
