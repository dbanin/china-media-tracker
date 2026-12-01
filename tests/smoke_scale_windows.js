/* The map's and the theme grid's color scales pool the window ending on each of up to 60 dates. C.scaleCap
   and C.themeScaleCap now reach those windows by sliding one window along the days (C.slidingCounts,
   C.slidingThemes) instead of summing each afresh with C.aggregateWindow and C.aggregateThemes. This
   checks that the two give the same scale, on the shipped daily files and on small hand made months
   with gaps, a day filed under the wrong month, empty days and unsorted or repeated end dates.
   Run with: node tests/smoke_scale_windows.js */
var fs = require("fs");
var path = require("path");
var C = require("../docs/compute.js");
function assert(cond, msg) { if (!cond) { console.error("FAIL: " + msg); process.exit(1); } }
function same(a, b) { return JSON.stringify(a) === JSON.stringify(b); }

/* The scale as it was computed before: one fresh aggregateWindow per sampled end date. */
function refScaleCap(months, endDates, latest, metric, windowDays, mode, ctxFor, maxSamples) {
  var dates = endDates || [], n = maxSamples || 60, pick = [];
  if (dates.length <= n) pick = dates.slice();
  else for (var i = 0; i < n; i++) pick.push(dates[Math.round(i * (dates.length - 1) / (n - 1))]);
  var vals = [], fullVals = [];
  var countries = (latest && latest.countries) || {};
  var firstDay = C.listDays(months)[0];
  pick.forEach(function (d) {
    var agg = C.aggregateWindow(months, d, windowDays);
    var full = !windowDays || !firstDay || C.shiftDate(d, -(windowDays - 1)) >= firstDay;
    Object.keys(countries).forEach(function (iso) {
      if (iso === C.WORLDWIDE_ISO) return;
      var entry = countries[iso];
      var ctx = ctxFor ? ctxFor(iso, entry, agg) : {};
      var mv = C.metricValue(agg.countries[iso], metric, entry.outlets_active, mode, agg.reviewed[iso], ctx);
      if (C.fillClass(entry, mv) === "value") { vals.push(mv.value); if (full) fullVals.push(mv.value); }
    });
  });
  var max = null;
  vals.forEach(function (v) { if (max === null || v > max) max = v; });
  var pool = fullVals.length ? fullVals : vals, breaks = [];
  for (var b = 1; b < C.KEY_STEPS; b++) breaks.push(C.percentile(pool, b / C.KEY_STEPS));
  return {cap: C.percentile(vals, 0.95), max: max, values: vals.length, dates: pick.length, breaks: pool.length ? breaks : null};
}
function refThemeScaleCap(months, endDates, windowDays, measureIndex, themeIds, iso, maxSamples) {
  var dates = endDates || [], n = maxSamples || 60, pick = [];
  if (dates.length <= n) pick = dates.slice();
  else for (var i = 0; i < n; i++) pick.push(dates[Math.round(i * (dates.length - 1) / (n - 1))]);
  var vals = [], max = null;
  pick.forEach(function (d) {
    var by = C.aggregateThemes(months, d, windowDays);
    Object.keys(by).forEach(function (c) {
      if (iso ? c !== iso : c === C.WORLDWIDE_ISO) return;
      (themeIds || Object.keys(by[c])).forEach(function (t) {
        var v = (by[c][t] || [0, 0, 0, 0])[measureIndex] || 0;
        if (v > 0) { vals.push(v); if (max === null || v > max) max = v; }
      });
    });
  });
  return {cap: C.percentile(vals, 0.95), max: max, values: vals.length, dates: pick.length};
}

var METRICS = Object.keys(C.METRICS);
var WINDOWS = [1, 7, 30, null];
var ROUTES = [null, {kind: "route", id: "wire_credit"}, {kind: "route", id: "distribution_stamp"}, {kind: "arrival", id: "press_release_section"}];
function ctxMaker(route, relay) {
  return function (iso, entry, agg) {
    return {topOutlets: entry.top_outlets, relay: relay, noRelayOutput: false,
            routeCount: route ? C.routeCount(agg, iso, route) : null, worldwide: iso === C.WORLDWIDE_ISO};
  };
}
/* quick: the shipped data is large, so there one metric of each kind is read over 30 days, and a route,
   the reviewed mode and the Total window on state origin counts only; the hand made months read every
   combination. */
var QUICK_METRICS = ["count_a", "per_outlet_b", "share_a", "share_of_output_china", "count_china"];
function checkScales(label, months, latest, endDates, themeIds, isos, quick) {
  var checked = 0;
  WINDOWS.forEach(function (w) {
    if (quick && w !== 30 && w !== null) return;
    ["all", "reviewed"].forEach(function (mode) {
      if (quick && mode === "reviewed" && w !== 30) return;
      METRICS.forEach(function (metric) {
        ROUTES.forEach(function (route) {
          if (route && C.METRICS[metric].measure !== "a") return;
          if (quick && QUICK_METRICS.indexOf(metric) === -1) return;
          if (quick && (route || mode !== "all" || w !== 30) && metric !== "count_a") return;
          if (quick && route && route.id !== "wire_credit") return;
          var ctx = ctxMaker(route, {measured: true, publishable: true});
          var got = C.scaleCap(months, endDates, latest, metric, w, mode, ctx);
          var want = refScaleCap(months, endDates, latest, metric, w, mode, ctx);
          assert(same(got, want), label + ": scale for " + metric + ", window " + w + ", " + mode + (route ? ", " + route.id : "") +
                 " matches the fresh sums: " + JSON.stringify(got) + " vs " + JSON.stringify(want));
          checked++;
        });
      });
      var plain = C.scaleCap(months, endDates, latest, "count_a", w, mode);
      assert(same(plain, refScaleCap(months, endDates, latest, "count_a", w, mode)), label + ": scale without a context, window " + w);
    });
    [0, 2, 3].forEach(function (mi) {
      if (quick && (mi !== 2 || w !== 30) && !(w === 30 && mi === 0)) return;
      [null].concat(quick ? isos.slice(0, 1) : isos).forEach(function (iso) {
        [themeIds, null].forEach(function (ids) {
          var got = C.themeScaleCap(months, endDates, w, mi, ids, iso);
          var want = refThemeScaleCap(months, endDates, w, mi, ids, iso);
          assert(same(got, want), label + ": theme scale, window " + w + ", slot " + mi + ", " + (iso || "every country") + " matches: " +
                 JSON.stringify(got) + " vs " + JSON.stringify(want));
          checked++;
        });
      });
    });
  });
  return checked;
}

/* 1. The shipped daily files, every month of them, sampled the way the page samples them. */
var DATA = path.join(__dirname, "..", "docs", "data");
var months = {};
fs.readdirSync(path.join(DATA, "daily")).filter(function (f) { return /^\d{4}-\d{2}\.json$/.test(f); }).forEach(function (f) {
  months[f.slice(0, 7)] = JSON.parse(fs.readFileSync(path.join(DATA, "daily", f), "utf8"));
});
var latest = JSON.parse(fs.readFileSync(path.join(DATA, "latest.json"), "utf8"));
var days = C.listDays(months);
var shippedChecks = 0;
if (days.length) {
  var themeIds = [];
  days.forEach(function (d) { var e = C.dayEntry(months, d); Object.keys((e && e.themes) || {}).forEach(function (c) { Object.keys(e.themes[c]).forEach(function (t) { if (themeIds.indexOf(t) === -1) themeIds.push(t); }); }); });
  var busiest = Object.keys(latest.countries || {}).filter(function (c) { return c !== C.WORLDWIDE_ISO; }).slice(0, 2);
  shippedChecks += checkScales("shipped data", months, latest, days, themeIds, busiest, true);
}

/* 2. Hand made months: a gap of several days, an empty day, a day filed under the wrong month (which
   aggregateWindow skips, since it looks a day up under its own month), a country that drops out of the
   window and comes back, and every route and review count. */
function day(countries, extra) {
  var e = {countries: {}, reviewed: {}, routes: {}, arrivals: {}, themes: {}};
  Object.keys(countries).forEach(function (iso) {
    var k = countries[iso];
    e.countries[iso] = Object.assign(C.emptyCounts(), {A: k[0], B: k[1], C: k[2], pending: k[3] || 0, tdisc: k[4] || 0, ta: k[0], tb: k[1], tchina: k[0] + k[1] + k[2]});
    e.reviewed[iso] = {A: Math.min(1, k[0]), B: 0, C: k[2] ? 1 : 0, N: 0};
    if (k[0]) e.routes[iso] = {wire_credit: k[0] - (k[0] > 1 ? 1 : 0), distribution_stamp: k[0] > 1 ? 1 : 0};
    if (k[0] > 2) e.arrivals[iso] = {press_release_section: 1};
    e.themes[iso] = {t1: [k[0] + k[1] + k[2], k[0] + k[1], k[0], k[1]], t2: [k[2], 0, 0, 0]};
  });
  return Object.assign(e, extra || {});
}
var hand = {
  "2026-08": {days: {
    "2026-08-29": day({ITA: [3, 1, 4, 0, 120], FRA: [0, 0, 2]}),
    "2026-08-30": day({ITA: [1, 0, 1, 1, 80]}),
    "2026-09-03": day({FRA: [9, 9, 9]})   /* filed under the wrong month: never read */
  }},
  "2026-09": {days: {
    "2026-09-01": day({ITA: [0, 2, 2, 0, 60], FRA: [5, 0, 1, 0, 300], WLD: [7, 0, 0, 0, 900]}),
    "2026-09-02": {countries: {}},
    "2026-09-06": day({FRA: [2, 1, 6, 2, 50], DEU: [4, 0, 0]}),
    "2026-09-07": day({ITA: [6, 0, 1, 0, 200], DEU: [1, 1, 1]}),
    "2026-09-30": day({ITA: [2, 0, 3]})
  }},
  "2026-10": {days: {"2026-10-01": day({DEU: [0, 0, 5, 0, 70], ITA: [1, 1, 1, 0, 90]})}}
};
var handLatest = {countries: {
  ITA: {coverage: "monitored", outlets_active: 6, top_outlets: 6},
  FRA: {coverage: "monitored", outlets_active: 3, top_outlets: 3},
  DEU: {coverage: "monitored", outlets_active: 8, top_outlets: 8},
  WLD: {coverage: "monitored", outlets_active: 4, top_outlets: 4},
  ESP: {coverage: "monitored", outlets_active: 2, top_outlets: 2}
}};
var handDays = C.listDays(hand);
var handChecks = checkScales("hand made months", hand, handLatest, handDays, ["t1", "t2"], ["ITA", "DEU"]);
handChecks += checkScales("unsorted end dates", hand, handLatest, handDays.slice().reverse(), ["t1"], ["FRA"]);
handChecks += checkScales("repeated end dates", hand, handLatest, ["2026-09-07", "2026-09-07", "2026-08-30", "2026-10-01"], ["t1", "t2"], []);
handChecks += checkScales("end dates past the last day", hand, handLatest, ["2026-10-05", "2026-12-31"], ["t1"], ["ITA"]);
handChecks += checkScales("no data", {}, handLatest, ["2026-09-01"], ["t1"], ["ITA"]);

/* 3. More end dates than the 60 the scale samples. */
var many = {"2026-07": {days: {}}, "2026-08": {days: {}}, "2026-09": {days: {}}};
for (var i = 0; i < 92; i++) {
  var d = C.shiftDate("2026-07-01", i);
  many[d.slice(0, 7)].days[d] = day({ITA: [i % 5, i % 3, i % 7, i % 2, 40 + i], FRA: [i % 4 === 0 ? 3 : 0, 0, i % 6]});
}
handChecks += checkScales("92 days sampled to 60", many, handLatest, C.listDays(many), ["t1", "t2"], ["FRA"]);

/* The window reached by sliding holds the sums aggregateWindow gives, country by country. */
var countsAt = C.slidingCounts(many, 30), themesAt = C.slidingThemes(many, 30);
C.listDays(many).forEach(function (d) {
  var fresh = C.aggregateWindow(many, d, 30), slid = countsAt(d), freshT = C.aggregateThemes(many, d, 30), slidT = themesAt(d);
  Object.keys(fresh.countries).forEach(function (iso) {
    Object.keys(C.EMPTY).forEach(function (k) {
      if (k === "uniqA" || k === "uniqAB") return;   /* distinct items, which the sliding counts leave out */
      assert(fresh.countries[iso][k] === slid.countries[iso][k], "sliding count " + k + " for " + iso + " on " + d);
    });
    assert(same(fresh.reviewed[iso], slid.reviewed[iso]), "sliding reviewed counts for " + iso + " on " + d);
    ["wire_credit", "distribution_stamp"].forEach(function (r) {
      assert(C.routeCount(fresh, iso, {kind: "route", id: r}) === C.routeCount(slid, iso, {kind: "route", id: r}), "sliding route " + r + " for " + iso + " on " + d);
    });
    ["t1", "t2"].forEach(function (t) { assert(same(freshT[iso][t], slidT[iso][t]), "sliding theme " + t + " for " + iso + " on " + d); });
  });
});

/* It is the point of the change: the pooled scale reads each day about twice, not once per end date. */
var reads = 0, counted = {};
Object.keys(many).forEach(function (m) {
  var src = many[m].days, wrapped = {};
  Object.keys(src).forEach(function (d) {
    Object.defineProperty(wrapped, d, {enumerable: true, get: function () { reads++; return src[d]; }});
  });
  counted[m] = {days: wrapped};
});
C.scaleCap(counted, C.listDays(counted), handLatest, "count_a", 30, "all");
assert(reads <= 2 * C.listDays(counted).length, "the 30 day scale over 92 days reads each day at most twice, not " + reads + " times");

console.log("scale windows ok: " + shippedChecks + " scales on the shipped data, " + handChecks + " on hand made months");
