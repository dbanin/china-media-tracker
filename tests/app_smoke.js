/* Smoke test for the pure helpers docs/app.js exposes on window.TrackerApp.helpers (country search ranking,
   the stale data notice, the tracker:select view fields, month keys, value formatting, cell ink).
   Needs d3, compute.js and app.js loaded first with a document that never finishes loading, so the page
   itself never initialises: tests/test_frontend_interface.py builds that under jsc (or node). */
(function () {
  var H = window.TrackerApp && window.TrackerApp.helpers;
  function assert(cond, msg) { if (!cond) throw new Error("FAIL: " + msg); }
  assert(H, "TrackerApp.helpers is exposed");

  /* Country search: an exact ISO code or alias first, then names that start with the query. */
  var names = {USA: "United States", AUS: "Australia", GBR: "United Kingdom", UKR: "Ukraine", NLD: "Netherlands", CHN: "China",
               CHL: "Chile", TCD: "Chad", BLR: "Belarus", DEU: "Germany", NER: "Niger", NGA: "Nigeria", KOR: "South Korea", PRK: "North Korea",
               DZA: "Algeria", CYP: "Cyprus"};
  var entries = Object.keys(names).map(function (iso) { return H.searchEntry(iso, names[iso], ""); })
    .sort(function (x, y) { return x.name.localeCompare(y.name); });
  function first(q) { var m = H.rankCountryMatches(entries, H.foldText(q.trim())); return m.length ? m[0].iso : null; }
  assert(first("us") === "USA", "us opens the United States, not Australia: " + first("us"));
  assert(first("US") === "USA" && first("U.S.") === "USA" && first("usa") === "USA" && first("united states") === "USA", "US, U.S., usa, united states");
  assert(first("uk") === "GBR", "uk opens the United Kingdom, not Ukraine: " + first("uk"));
  var uk = H.rankCountryMatches(entries, "uk").map(function (e) { return e.iso; });
  assert(uk[0] === "GBR" && uk[1] === "UKR", "Ukraine follows the United Kingdom for uk: " + uk.join(","));
  assert(first("holland") === "NLD" && first("Holland") === "NLD", "Holland is the Netherlands");
  assert(first("PRC") === "CHN" && first("chn") === "CHN", "PRC and CHN are China");
  assert(first("ger") === "DEU", "a name that starts with the query beats one that contains it: " + first("ger"));
  assert(first("aus") === "AUS" && first("aust") === "AUS", "aus is Australia");
  assert(first("korea") === "PRK" && H.rankCountryMatches(entries, "korea").length === 2, "both Koreas, alphabetical");
  assert(H.rankCountryMatches(entries, "").length === entries.length, "an empty query lists every country");
  assert(H.rankCountryMatches(entries, "zzz").length === 0, "no match");

  /* Stale data and mixed exports. */
  var now = Date.parse("2026-10-17T12:00:00Z");
  var meta = function (h, extra) { var m = {generated_at: new Date(now - h * 36e5).toISOString().replace(".000Z", "+00:00")}; for (var k in (extra || {})) m[k] = extra[k]; return m; };
  assert(H.staleLines(meta(10), [], now).length === 0, "ten hours old is not stale");
  var l30 = H.staleLines(meta(30), [], now);
  assert(l30.length === 1 && /30 hours ago/.test(l30[0]) && /out of date/.test(l30[0]), "thirty hours old is stale: " + l30);
  assert(/3 days ago/.test(H.staleLines(meta(75), [], now)[0]), "days past 48 hours");
  assert(H.staleLines(meta(75, {stale_after_hours: 96}), [], now).length === 0, "an export's own stale_after_hours replaces 24");
  assert(H.staleLines(null, [], now).length === 0 && H.staleLines({}, [], now).length === 0, "no meta, no notice");
  var m0 = meta(2), t0 = m0.generated_at, plus = function (s) { return new Date(Date.parse(t0) + s * 1000).toISOString(); };
  var gens = [{url: "data/meta.json", at: t0, schema: 13}, {url: "data/latest.json", at: plus(20), schema: 13}, {url: "data/outlets.json", at: plus(-5), schema: null}];
  assert(H.staleLines(m0, gens, now).length === 0, "files of one export, seconds apart, are one generation");
  var mixed = H.staleLines(m0, gens.concat([{url: "data/spikes.json", at: plus(-26 * 3600), schema: 13}]), now);
  assert(mixed.length === 1 && /different exports/.test(mixed[0]) && /spikes\.json/.test(mixed[0]) && !/latest\.json/.test(mixed[0]), "a file a day older is named: " + mixed);
  var schemas = H.staleLines(m0, gens.concat([{url: "data/daily/2026-10.json", at: plus(30), schema: 12}]), now);
  assert(schemas.length === 1 && /schema versions 12 and 13/.test(schemas[0]), "mixed schema versions: " + schemas);

  /* The newest discovery against the reader's clock: a collector that stopped, whether or not exports still ran. */
  var mdisc = function (exportH, discH) { var m = meta(exportH); m.last_discovered = new Date(now - discH * 36e5).toISOString(); return m; };
  assert(H.staleLines(mdisc(10, 11), [], now).length === 0, "an export of ten hours with items an hour older is fresh");
  var still = H.staleLines(mdisc(2, 30), [], now);
  assert(still.length === 1 && /No new item has been collected for 30 hours/.test(still[0]) && /while the export still ran/.test(still[0]),
    "items 30 hours old in a fresh export: collection stopped while exports ran: " + still);
  var both = H.staleLines(mdisc(80, 80.5), [], now);
  assert(both.length === 1 && /for 3 days/.test(both[0]) && /and the data was exported at/.test(both[0]) && !/This data was exported/.test(both[0]),
    "a collector stopped entirely is said once: " + both);
  /* What the input watch found quiet, with since when. */
  var iw = {checked_at: "2026-10-17T11:30:00+00:00", quiet: [
    {level: "collector", id: "discovery", since: "2026-10-16T20:00:00+00:00", checks: ["collector_quiet"]},
    {level: "country", id: "country:NIU", country: "NIU", since: "2026-10-11T04:00:00+00:00", checks: ["no_poll"]},
    {level: "input", id: "cl_biobio", name: "BioBioChile", country: "CHL", since: "2026-11-09T22:00:00+00:00", checks: ["no_relevant", "stale_entries"]},
    {level: "group", id: "group:FJI", country: "FJI", since: null, checks: ["no_relevant"]}]};
  var names2 = function (c) { return {NIU: "Niue", CHL: "Chile", FJI: "Fiji"}[c] || c; };
  var ql = H.quietLines(iw, names2);
  assert(ql.length === 3, "collector, country and outlet lines: " + ql.join(" | "));
  assert(/^Collection has stopped \(input watch of 2026-10-17 11:30 UTC\): no item discovered from any outlet since 2026-10-16 20:00 UTC/.test(ql[0]), ql[0]);
  assert(/^A whole country has gone quiet .*Niue: no feed of its outlets has answered since 2026-10-11\. Its recent zeros/.test(ql[1]), ql[1]);
  assert(/^2 outlets or groups of outlets have gone quiet .*BioBioChile \(Chile\) since 2026-11-09, small outlets of Fiji\./.test(ql[2]), ql[2]);
  assert(H.quietLines(null).length === 0 && H.quietLines({quiet: []}).length === 0 && H.quietLines({quiet: "x"}).length === 0, "nothing quiet, no line");
  var many = {quiet: []};
  for (var qi = 0; qi < 8; qi++) many.quiet.push({level: "input", id: "o" + qi, name: "Outlet " + qi});
  assert(/^8 outlets have gone quiet: .*Outlet 4, and 3 more\./.test(H.quietLines(many)[0]) && !/Outlet 5/.test(H.quietLines(many)[0]), "five named, the rest counted");
  assert(/^One outlet has gone quiet: Outlet 0\./.test(H.quietLines({quiet: [many.quiet[0]]})[0]), "one outlet");
  assert(H.staleLines({generated_at: meta(1).generated_at, input_watch: iw}, [], now, names2).length === 3, "the stale notice carries the quiet lines");
  [ql.join(" "), still[0], both[0]].forEach(function (t) { assert(!/[\u2013\u2014]/.test(t), "no en or em dash: " + t); });

  /* tracker:select view fields: an unusual day opens as state origin, That day, Both. */
  var v = H.viewFields({iso: "AUS", day: "2026-10-02", measure: "a", window: 1, distribution: "both"});
  assert(v.measure === "a" && v.window === 1 && v.distribution === "both", "spike fields");
  v = H.viewFields({measure: "state_origin", window: "that_day", distribution: "country"});
  assert(v.measure === "a" && v.window === 1 && v.distribution === "country", "named forms");
  v = H.viewFields({measure: "china", window: "total"});
  assert(v.measure === "china" && v.window === "all" && v.distribution === null, "total");
  v = H.viewFields({measure: "nope", window: 99, distribution: "everywhere"});
  assert(v.measure === null && v.window === null && v.distribution === null, "unknown values are ignored");
  v = H.viewFields({iso: "AUS", day: "2026-10-02"});
  assert(v.measure === null && v.window === null && v.distribution === null, "the old {iso, day} event changes no control");

  /* Month keys from global_series.json, in order, once each. */
  var mk = H.monthKeys([{date: "2026-10-02"}, {date: "2026-09-30"}, {date: "2026-10-01"}, {date: "2026-08-15"}, null, {}]);
  assert(mk.join(",") === "2026-08,2026-09,2026-10", "month keys: " + mk);

  /* % of all its news reads per 1,000 items, never a 0.0% that hides a real value. */
  assert(H.valueText(0.00014, "share_of_output_a") === "0.14 per 1,000", H.valueText(0.00014, "share_of_output_a"));
  assert(H.valueText(0.025, "share_of_output_a") === "25 per 1,000", H.valueText(0.025, "share_of_output_a"));
  assert(H.valueText(0, "share_of_output_a") === "0 per 1,000" && H.valueText(null, "share_of_output_china") === "n/a", "zero and n/a");
  assert(H.valueText(0.25, "share_a") === "25.0%" && H.valueText(12, "count_a") === "12", "other metrics unchanged");
  /* A count reads with thousands separators, as every other count on the page does. */
  assert(H.valueText(10043, "count_china") === "10,043" && H.valueText(null, "count_a") === "n/a", "counts take commas: " + H.valueText(10043, "count_china"));

  /* The ranked list never prints a country the map leaves off its color scale as an observed 0. */
  var gapOff = H.offScale("gap", 0, {gap_reason: "China is the origin of the content and is deliberately not monitored."});
  assert(gapOff && gapOff.text === "Coverage gap" && gapOff.title === "Coverage gap: China is the origin of the content and is deliberately not monitored.", "a gap is named, with its reason: " + JSON.stringify(gapOff));
  assert(H.offScale("inactive", 0, {outlets_total: 3}).title === "3 outlets registered, none active" && H.offScale("inactive", null, {outlets_total: 1}).title === "1 outlet registered, none active", "inactive says how many outlets");
  assert(H.offScale("nodata", 0, {}).text === "No China coverage" && H.offScale("unreadable", 0, {}).text === "No keyword list" && H.offScale("nocoverage", null, null).text === "Not monitored", "the map key's names");
  assert(H.offScale("zero", 0, {}) === null && H.offScale("value", 4, {}) === null && H.offScale("sparse", null, {}) === null, "countries on the scale keep their number");
  assert(H.offScale("inactive", 5, {outlets_total: 2}) === null, "a country whose outlets went inactive keeps a count it has in the window");
  var ordered = H.orderBarRows([{iso: "ITA", fill: "value", value: 9}, {iso: "ATA", fill: "gap", value: 0}, {iso: "AFG", fill: "zero", value: 0},
                                {iso: "COK", fill: "inactive", value: 0}, {iso: "XSP", fill: "sparse", value: null}], {ATA: {}, COK: {}}).map(function (r) { return r.iso; });
  assert(ordered.join(",") === "ITA,AFG,XSP,ATA,COK", "off-scale countries go last, each part in its order: " + ordered);

  /* Cell ink: dark from Lab lightness 55, so the L 62 step (light ink at 2.6:1 before) takes dark ink. */
  assert(H.inkOn("rgb(230, 114, 91)") === "#0c0d0f", "L 62 step takes dark ink");
  assert(H.inkOn("rgb(61, 3, 6)") === "#f3ede2" && H.inkOn("rgb(158, 15, 23)") === "#f3ede2", "darker steps keep light ink");
  assert(H.inkOn("rgb(210, 58, 46)") === "#ffffff", "the middle red, under 4.5:1 with cream or dark ink, takes white");
  /* State origin by issuer: state-owned enterprises and SAR government bodies apart, private releases as their own count. */
  var it = {by_type: {state_media: {A: 900}, state_owned_enterprise: {A: 41, B: 0}, sar_government: {A: 7}, private_release: {C: 30, not_relevant: 12}, none: {C: 5}}, unrecorded: 1200};
  var line = H.issuerLineText(it);
  /* Held apart from state origin since the owner's decisions of 2026-11-24 (codes S and H); an older export's A is read the same. */
  assert(/41 labels are releases of state-owned enterprises/.test(line) && /7 come from Hong Kong or Macao SAR/.test(line) && /held apart, not counted as state origin/.test(line), "issuer line: " + line);
  var it2 = {by_type: {state_owned_enterprise: {S: 3}, sar_government: {H: 2}}, unrecorded: 0};
  assert(/^3 labels are releases/.test(H.issuerLineText(it2)) && /and 2 come from/.test(H.issuerLineText(it2)), "issuer line S and H: " + H.issuerLineText(it2));
  assert(/42 releases from private issuers/.test(line) && /1,200 labels were made before the issuer rule/.test(line), "private and unrecorded: " + line);
  assert(H.issuerLineText(undefined) === "" && H.issuerLineText({}) === "" && H.issuerLineText({by_type: {}, unrecorded: 0}) === "", "older data shows no line");
  assert(/State-owned enterprise/.test(H.issuerBadge("state_owned_enterprise")) && H.issuerBadge("none") === "" && H.issuerBadge(undefined) === "", "issuer badge");
  /* An excluded language is not read at all: its own sentence, never the keyword list one. */
  var ln = H.languageNotes({language_support: "partial", languages: ["en"], excluded_languages: {zh: 3}});
  assert(ln.length === 1 && /registered but not monitored \(project rule\)/.test(ln[0]) && !/Keyword lists/.test(ln[0]), "excluded language: " + ln);
  assert(H.languageNotes({language_support: "partial", languages: ["en"], excluded_languages: ["zh"]}).length === 1, "a list works too");
  var kp = H.languageNotes({language_support: "partial", languages: ["en", "sw"], excluded_languages: {}});
  assert(kp.length === 1 && /Keyword lists cover only some/.test(kp[0]), "genuinely partial keyword coverage keeps its note");
  assert(H.languageNotes({language_support: "partial", languages: ["en", "sw"]}).length === 1, "older data without the field");
  assert(H.languageNotes({language_support: "full", languages: ["en"]}).length === 0, "full support, no note");
  /* Header links (site QA 2026-10-29): a link whose section is missing or hidden is hidden with it. */
  var shownIds = {"map-card": 1, themes: 1, method: 1};
  var nh = H.navHidden(["#map-card", "#copies-map", "#themes", "#nowhere", "javascript:alert(1)", "", "#method"], function (id) { return !!shownIds[id]; });
  assert(nh.join(",") === "false,true,false,true,true,true,false", "nav links follow their sections: " + nh);
  assert(H.navHidden(null, function () { return true; }).length === 0, "no links, nothing to do");
  /* Methodology contents (site QA 2026-11-30): the part being read is the last one whose top has passed the reading
     line; a part not shown (null) is skipped, and above the first part nothing is marked. */
  assert(H.tocCurrent([120, 400, 900], 270) === 0, "first part");
  assert(H.tocCurrent([-900, -300, 100], 270) === 2, "last part passed: " + H.tocCurrent([-900, -300, 100], 270));
  assert(H.tocCurrent([-900, null, 600], 270) === 0, "a hidden part is skipped");
  assert(H.tocCurrent([-900, -400, null], 270) === 1, "a hidden last part is never marked");
  assert(H.tocCurrent([300, 900], 270) === -1 && H.tocCurrent([], 270) === -1 && H.tocCurrent(null, 270) === -1, "above the first part, nothing");
  assert(H.tocCurrent([270], 270) === 0, "a part right on the line is current");
  /* Wide tables (site QA 2026-11-30): a table scrolls only when wider than its column by more than rounding; it
     is scrolled once it leaves its first column (the pinned labels take a rule) and at its end once the last
     column is in view (the fade goes); a table that fits, or is not shown, is none of these. */
  var wt = function (sw, cw, l) { var s = H.wideTableState(sw, cw, l); return [s.scrolls, s.scrolled, s.atEnd].join(","); };
  assert(wt(1121, 309, 0) === "true,false,false", "a wide table at its start: " + wt(1121, 309, 0));
  assert(wt(1121, 309, 300) === "true,true,false", "scrolled part way: " + wt(1121, 309, 300));
  assert(wt(1121, 309, 812) === "true,true,true", "scrolled to the end: " + wt(1121, 309, 812));
  assert(wt(311, 309, 0) === "false,false,false" && wt(309, 309, 0) === "false,false,false", "a table that fits does not scroll");
  assert(wt(0, 0, 0) === "false,false,false", "a hidden table does not scroll");
  /* Links to a view (site QA 2026-11-30): the address carries the map's view, defaults and the last complete
     day left out, and a link read back gives the same fields; other parameters and the deploy heal's v and s survive. */
  var vq = H.viewQuery({country: "ITA", day: "2026-11-20", lastDay: "2026-11-29", window: 7, measure: "b", basis: "per_outlet",
                        distribution: "country", route: "", mode: "reviewed"});
  assert(vq === "country=ITA&day=2026-11-20&window=7&measure=b&basis=per_outlet&distribution=country&mode=reviewed", "view query: " + vq);
  assert(H.viewQuery({country: null, day: "2026-11-29", lastDay: "2026-11-29", window: 30, measure: "a", basis: "count", distribution: "both", route: "", mode: "all"}) === "",
    "the default view on the last complete day is the bare address");
  assert(H.viewQuery({window: "all", route: "route:wire_credit"}) === "window=all&route=route:wire_credit", "Total and a route: " + H.viewQuery({window: "all", route: "route:wire_credit"}));
  var pv = H.parseViewQuery("?" + vq + "&foo=1&country=");
  assert(pv.country === "ITA" && pv.day === "2026-11-20" && pv.window === "7" && pv.measure === "b" && pv.basis === "per_outlet" &&
         pv.distribution === "country" && pv.mode === "reviewed" && !("foo" in pv), "view query read back: " + JSON.stringify(pv));
  assert(H.parseViewQuery("?route=route%3Awire_credit").route === "route:wire_credit", "an encoded route is decoded");
  assert(Object.keys(H.parseViewQuery("")).length === 0 && Object.keys(H.parseViewQuery("?%E0%A4%A=1")).length === 0, "nothing, or a broken escape, asks for nothing");
  /* Every country link the page writes opens again (site QA 2026-11-30): an ISO code it knows, in any case, or
     an outline that has no ISO code by its name, as a click on it writes it; a code or name it does not know is
     ignored. Human-reviewed only is followed only once a review has been recorded, since before that its switch
     is hidden and the map and the list would be blank. */
  var knownIso = function (c) { return c === "ITA" || c === "XKX"; }, outlines = ["N. Cyprus", "Somaliland"];
  assert(H.linkedCountry("ITA", knownIso, outlines) === "ITA" && H.linkedCountry("ita", knownIso, outlines) === "ITA", "an ISO code, any case");
  assert(H.linkedCountry("ZZZ", knownIso, outlines) === null && H.linkedCountry("Italy", knownIso, outlines) === null && H.linkedCountry("", knownIso, outlines) === null, "an unknown code or a bare name opens nothing");
  assert(H.linkedCountry("name:Somaliland", knownIso, outlines) === "name:Somaliland", "an outline without an ISO code, by its name");
  assert(H.linkedCountry("name:n. cyprus", knownIso, outlines) === "name:N. Cyprus", "the outline's own spelling: " + H.linkedCountry("name:n. cyprus", knownIso, outlines));
  assert(H.linkedCountry("name:Atlantis", knownIso, outlines) === null && H.linkedCountry("name:Somaliland", knownIso, null) === null, "a name no outline carries, or no map drawn, opens nothing");
  var written = H.parseViewQuery("?" + H.viewQuery({country: "name:N. Cyprus"})).country;
  assert(H.linkedCountry(written, knownIso, outlines) === "name:N. Cyprus", "the address written for an outline reads back: " + written);
  assert(H.linkedMode("reviewed", true) === "reviewed" && H.linkedMode("all", true) === "all" && H.linkedMode("all", false) === "all", "a mode the page offers");
  assert(H.linkedMode("reviewed", false) === null && H.linkedMode("bogus", true) === null && H.linkedMode(undefined, true) === null, "no review recorded, or no such mode: left as it is");
  var vk = ["country", "day", "window", "measure", "basis", "distribution", "route", "mode"];
  assert(H.mergeQuery("?v=98&country=ITA&window=7", vk, "country=AUS") === "v=98&country=AUS", "the view is replaced, v kept: " + H.mergeQuery("?v=98&country=ITA&window=7", vk, "country=AUS"));
  assert(H.mergeQuery("?v=98&s=20&country=ITA&window=7", ["v", "s"], "v=99") === "country=ITA&window=7&v=99", "the self heal keeps the view");
  assert(H.mergeQuery("", vk, "") === "" && H.mergeQuery("?v=98", vk, "") === "v=98", "nothing to add");
  /* The theme curve follows the Distribution toggle, as the theme counter's totals do (site QA 2026-11-30):
     it used to sum every country and the worldwide wires whatever the toggle showed. Slots: 0 all China
     coverage, 2 state origin, 3 unchecked state sourcing. */
  var cnt = function (a, b, c, p) { return {A: a, B: b, C: c, pending: p}; };
  var dayC = {ITA: cnt(3, 1, 10, 2), FRA: cnt(1, 0, 4, 0), WLD: cnt(5, 0, 0, 0)};
  assert(H.themeDayTotal(dayC, "", "both", 2) === 9, "both: every country and the wires: " + H.themeDayTotal(dayC, "", "both", 2));
  assert(H.themeDayTotal(dayC, "", "country", 2) === 4, "country outlets: the wires left out: " + H.themeDayTotal(dayC, "", "country", 2));
  assert(H.themeDayTotal(dayC, "", "wires", 2) === 5, "worldwide wires: the wires alone: " + H.themeDayTotal(dayC, "", "wires", 2));
  assert(H.themeDayTotal(dayC, "", "country", 0) === 21 && H.themeDayTotal(dayC, "", "both", 3) === 1, "all China coverage and unchecked sourcing slots");
  assert(H.themeDayTotal(dayC, "ITA", "country", 2) === 3 && H.themeDayTotal(dayC, "DEU", "both", 2) === 0 && H.themeDayTotal(null, "", "both", 2) === 0,
    "one country: its own count; a country or day with nothing: zero");
  assert(H.themeCurveSubject("Italy", "wires") === "in Italy", "a selected country names itself");
  assert(H.themeCurveSubject("", "both") === "in all monitored countries" && H.themeCurveSubject("", "wires") === "on the worldwide wires alone" &&
         H.themeCurveSubject("", "country") === "in the country outlets of all monitored countries", "the hint says which outlets the curve sums");
  /* The country panel's article list comes 20 at a time (site QA 2026-11-30): the line under it says how many of
     the list are shown and that the list is a capped sample of the panel's counts, never all of them. */
  assert(H.articlePage === 20, "twenty articles a page: " + H.articlePage);
  var part = H.articlesShownText(20, 80), whole = H.articlesShownText(80, 80);
  assert(/^Showing 20 of the 80 articles in this list\. /.test(part) && /^All 80 articles in this list are shown\. /.test(whole), "shown of total: " + part + " | " + whole);
  assert([part, whole].every(function (t) { return /fixed number/.test(t) && /newest first/.test(t) && /rather than listing them all\.$/.test(t); }), "the list says it samples the counts: " + part);
  assert(H.articlesShownText(1200, 1500).indexOf("1,200 of the 1,500") > 0, "thousands separators");
  /* The map card's load status line (site QA 2026-11-30): loading text until the data arrives, then nothing when the
     page is whole, or one sentence per problem, never the quiet outlet notes, which stay in Notes on these figures. */
  assert(H.loadStatusText({}) === "" && H.loadStatusText(null) === "", "a whole page needs no status line");
  assert(H.loadStatusText({failed: 1}) === "1 data file could not be loaded, so every figure drawn from it reads as zero and this page is incomplete.", "one file: " + H.loadStatusText({failed: 1}));
  assert(/^3 data files could not be loaded, so every figure drawn from them reads as zero/.test(H.loadStatusText({failed: 3})), "three files: " + H.loadStatusText({failed: 3}));
  assert(/^The data could not be loaded, so the map, the ranked list and every figure on this page are empty\.$/.test(H.loadStatusText({loadError: true, failed: 2})), "a failed load is said once, not as missing files too");
  assert(H.loadStatusText({drawFailed: 2}) === "Part of the page could not be drawn.", "a part that failed to draw");
  assert(H.loadStatusText({stale: true}) === "The data may be out of date, or its files come from different exports.", "stale or mixed exports");
  var allThree = H.loadStatusText({failed: 1, drawFailed: 1, stale: true});
  assert(allThree.indexOf("1 data file could not be loaded") === 0 && allThree.indexOf("could not be drawn") > 0 && /different exports\.$/.test(allThree), "every problem, in order: " + allThree);
  assert(/^Loading the latest figures\./.test(H.loadText) && /^Still loading the latest figures\./.test(H.loadSlowText) && /slow connection/.test(H.loadSlowText), "the loading lines");
  [H.loadText, H.loadSlowText, allThree, H.loadStatusText({loadError: true})].forEach(function (t) {
    assert(!/[\u2013\u2014]/.test(t) && !/\b(we|our)\b/i.test(t), "no dashes or first person: " + t);
  });
  /* Keyboard focus across a redraw of the country panel (site QA 2026-11-30): the panel is drawn again whole, and
     the focus used to drop to the top of the page. It goes back to the same element when the new panel has it,
     from Load every day to the time series those days fill, and otherwise to the panel's heading; focus that was
     not in the panel is left alone. */
  var has = function (ids) { return function (id) { return ids.indexOf(id) !== -1; }; };
  assert(H.panelFocusAfter(null, has(["panel-close"])) === null && H.panelFocusAfter(undefined, has([])) === null, "focus elsewhere is left alone");
  assert(H.panelFocusAfter("panel-link", has(["panel-close", "panel-link", "mini"])) === "panel-link", "Copy link keeps the focus");
  assert(H.panelFocusAfter("mini-load", has(["panel-close", "mini"])) === "mini", "Load every day hands the focus to the time series");
  assert(H.panelFocusAfter("mini-load", has(["panel-close"])) === "heading", "no time series: the heading");
  assert(H.panelFocusAfter("panel-close", has([])) === "heading", "Close leaves Select a country: the heading");
  assert(H.panelFocusAfter("", has(["panel-close", "mini"])) === "heading", "a jump button or article link without an id: the heading");
  /* Start here route cards (site QA 2026-12-01): a card sets the Route select, and pressing the card of the route
     in force goes back to every route; a route the select does not offer changes nothing. The page then moves to
     the view on screen: the map, else the ranked list that replaces it on a phone or under View, Ranked list. A
     hidden map cannot be scrolled to, so a card used to leave the page where it was. */
  var opts = ["", "route:wire_credit", "route:distribution_stamp", "arrival:press_release_section"];
  assert(H.routeCardValue("", "wire_credit", opts) === "route:wire_credit", "a card sets its route");
  assert(H.routeCardValue("route:distribution_stamp", "wire_credit", opts) === "route:wire_credit", "a card replaces another route");
  assert(H.routeCardValue("arrival:press_release_section", "wire_credit", opts) === "route:wire_credit", "a card replaces an arrival filter");
  assert(H.routeCardValue("route:wire_credit", "wire_credit", opts) === "", "the card in force goes back to every route");
  assert(H.routeCardValue("", "no_such_route", opts) === null && H.routeCardValue("", "wire_credit", []) === null, "an unknown route changes nothing");
  assert(H.routeCardTarget(true, false) === "map-wrap" && H.routeCardTarget(true, true) === "map-wrap", "the map when it is shown");
  assert(H.routeCardTarget(false, true) === "bars-wrap", "the ranked list on a phone or under View, Ranked list");
  assert(H.routeCardTarget(false, false) === "map-card", "the map card when neither is shown");
  console.log("app smoke ok");
})();
