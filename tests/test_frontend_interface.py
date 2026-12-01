"""The site interface (docs/app.js, docs/index.html controls, docs/style.css): the pure helpers run under
jsc or node (tests/app_smoke.js), and the markup and wiring the browser checks rely on are asserted here."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
JSC = Path("/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc")


def _app():
    return (DOCS / "app.js").read_text(encoding="utf-8")


def _html():
    return (DOCS / "index.html").read_text(encoding="utf-8")


def test_app_helpers_smoke(tmp_path):
    """app.js loads with no page around it (init waits for a document that never finishes loading) and its
    helpers pass tests/app_smoke.js."""
    stub = ('var document = {readyState: "loading", addEventListener: function () {}, getElementById: function () { return null; },'
            ' querySelector: function () { return null; }, querySelectorAll: function () { return []; }};\n')
    files = [DOCS / "vendor" / "d3.v7.min.js", DOCS / "compute.js", DOCS / "app.js", ROOT / "tests" / "app_smoke.js"]
    if JSC.exists():
        shim = tmp_path / "shim.js"
        shim.write_text("var self = this; var window = this;\n"
                        'var console = {log: function (s) { print(String(s)); }, error: function (s) { print("ERROR " + String(s)); }};\n'
                        + stub + "".join('load("%s");\n' % f for f in files), encoding="utf-8")
        r = subprocess.run([str(JSC), str(shim)], capture_output=True, text=True)
    elif shutil.which("node"):
        shim = tmp_path / "shim.js"
        shim.write_text("const fs = require('fs'), vm = require('vm');\n"
                        "const ctx = {console: console, Date: Date}; ctx.self = ctx; ctx.window = ctx; vm.createContext(ctx);\n"
                        "vm.runInContext(%r, ctx);\n" % stub
                        + "".join("vm.runInContext(fs.readFileSync(%r, 'utf8'), ctx);\n" % str(f) for f in files), encoding="utf-8")
        r = subprocess.run(["node", str(shim)], capture_output=True, text=True)
    else:
        pytest.skip("neither jsc nor node is installed")
    assert r.returncode == 0 and "app smoke ok" in r.stdout, r.stdout + r.stderr


def test_segmented_controls_are_labelled_groups():
    """Every segmented control in the page is a labelled group whose buttons carry aria-pressed, as the
    Distribution toggle always was; the page keeps the attribute in step (syncPressed)."""
    html = _html()
    segs = re.findall(r'<div class="segment[^"]*"[^>]*>', html)
    assert len(segs) >= 14
    for s in segs:
        assert 'role="group"' in s and ("aria-labelledby=" in s or "aria-label=" in s), s
        m = re.search(r'aria-labelledby="([^"]+)"', s)
        if m:
            assert html.count('id="%s"' % m.group(1)) == 1, m.group(1)
    for block in re.findall(r'<div class="segment[^"]*"[^>]*>(.*?)</div>', html, re.S):
        for b in re.findall(r"<button[^>]*>", block):
            assert 'aria-pressed="%s"' % ("true" if 'class="active"' in b else "false") in b, b
    app = _app()
    assert "function syncPressed()" in app and app.count("syncPressed();") >= 6


def test_ranked_list_has_its_own_scope_and_country_search():
    """#map-wrap is hidden at 720 pixels or less, so the ranked list carries Scope and a Country search."""
    html = _html()
    bars = re.search(r'<div class="bars-head">(.*?)<p id="bars-caption"', html, re.S).group(1)
    assert "data-scope-group" in bars and 'id="list-country"' in bars and "data-country-pick" in bars
    assert len(re.findall(r'id="list-country-list"', html)) == 1


def test_small_screen_view_toggle_list_cut_and_panel_reveal():
    app = _app()
    assert '"(max-width: 720px)"' in app and "function syncDefaultView()" in app and 'syncViewButtons(smallScreen() ? "list" : "map")' in app
    assert "var BARS_SMALL = 25" in app and 'id="bars-more"' in app
    assert "function revealPanel(force)" in app and "state._revealed = state.selected ? revealPanel(false) : false;" in app


def test_timeline_ends_on_the_last_complete_day():
    app = _app()
    setup = app[app.index("function setupTimeline()"):app.index("function setDay(i)")]
    assert "(!lastDay || d <= lastDay)" in setup and "scrub.value = Math.max(0, tlDays.length - 1);" in setup
    assert "if (Number(el(\"scrub\").value) >= tlDays.length - 1) setDay(0);" in app
    assert "if (Number(el(\"th-scrub\").value) >= tlDays.length - 1) setThemeDay(0);" in app


def test_opening_load_reads_only_the_months_the_default_view_needs():
    """Only the months covering the 31 days ending the last complete day load first; every other consumer
    waits for ensureAllMonths or falls back to global_series.json and the export's totals."""
    app = _app()
    load = app[app.index("function loadAll()"):app.index("function renderLoadFailures()")]
    assert "C.shiftDate(openingDay, -30).slice(0, 7)" in load and "m >= firstMonth" in load
    for consumer in ("function togglePlay()", "function toggleThemePlay()", "function exportDaily()"):
        body = app[app.index(consumer):app.index(consumer) + 400]
        assert "ensureAllMonths()" in body, consumer
    assert "demandMonths(state.endDate, state.windowDays)" in app and "demandThemeMonths()" in app
    assert "function exportAllTimeAgg(lastDay)" in app and "function seriesTotal(d, mi, distribution)" in app
    assert "function scaleDays(w)" in app and "partialScaleNote()" in app


def test_spike_event_sets_measure_window_and_distribution():
    app = _app()
    listener = app[app.index('document.addEventListener("tracker:select"'):]
    assert "openView(d);" in listener[:400]
    assert "open: openView" in app and "function viewFields(d)" in app


def test_share_of_output_reads_per_thousand_with_its_denominator():
    app = _app()
    assert "function outputShareGap(own, entry)" in app and "function valueText(v, metric)" in app
    assert "per 1,000 items published by each country's counted outlets" in app
    assert "<h3>Monitored outlets, all time to the last export</h3>" in app


def test_route_select_is_disabled_off_state_origin():
    app, html = _app(), _html()
    assert 'sel.disabled = state.measure !== "a";' in app
    assert 'id="route-note"' in html and 'aria-describedby="route-note"' in html


def test_contrast_tokens():
    css = (DOCS / "style.css").read_text(encoding="utf-8")
    m = re.search(r"--ash-faint:\s*#([0-9a-fA-F]{6})", css)
    assert m and int(m.group(1)[:2], 16) >= 0x8d, "--ash-faint at least #8d877c"
    assert "contrastOf(color, best) >= 4.5" in _app(), "shaded cells pick ink by WCAG contrast, white where neither ink reaches 4.5:1"


def test_new_human_study_states_have_their_own_words():
    """sample_superseded and stale have a sentence each, and a failure with no kappa uses failed_reason."""
    app = _app()
    assert 'sample_superseded: "the first hand coding sample was set aside' in app
    assert 'stale: "the last study checked labels made under earlier instructions"' in app
    short = app[app.index("function humanStudyShort()"):app.index("function stabilityUnstable()")]
    assert short.index("studyFailedReason()") < short.index('"hand coding put kappa below "')
    assert "hs.failed_reason" in app[app.index("function studyFailedReason()"):app.index("function studyFailedReason()") + 400]


def test_issuer_line_and_badge():
    app = _app()
    assert "renderIssuerLine();" in app and "issuerBadge(a.issuer_type)" in app


def test_findings_box_names_both_distributions_and_stale_notice():
    app = _app()
    assert '" (both distributions)"' in app
    assert '["renderStaleNotice", renderStaleNotice]' in app and "function staleLines(meta, gens, now, nameOf)" in app


def test_article_sources_read_as_names_not_rule_ids():
    """The article list names each Chinese source: trigger rule ids the export passes bare (ruleset 2026.10.1
    triggers have no name in pipeline/export.py yet) go through C.sourceNames (checked in
    tests/frontend_smoke.js), with the id kept in a tooltip, and the names are set apart by semicolons
    because some carry a comma."""
    app = _app()
    line = app[app.index("Chinese sources carried: ") - 200:app.index("Chinese sources carried: ") + 400]
    assert "C.sourceNames(a.sources)" in line and 'Matched by the rule ' in line and '.join("; ")' in line
    assert "a.sources.join(" not in app


def test_map_card_puts_the_timeline_under_the_map():
    """The timeline drives the map, so it sits straight under the map (before the color key) and Play stays on
    screen with it; the timeline's notes follow the key, and the key hides whenever the map does."""
    html = _html()
    main = html[html.index("<main>"):html.index("</main>")]
    wrap = main[main.index('<div id="map-wrap">'):main.index('<div id="bars-wrap">')]
    assert 'id="legend"' not in wrap and 'id="map"' in wrap
    order = [main.index(s) for s in ('<div id="map-wrap">', '<div id="timeline"', '<div id="legend"></div>',
                                     'id="timeline-notes"', 'id="tl-hint"', '<aside id="panel">')]
    assert order == sorted(order), order
    tl = main[main.index('<div id="timeline"'):main.index('<div id="legend"></div>')]
    assert 'id="play"' in tl and 'id="scrub"' in tl and 'id="tl-hint"' not in tl
    css = (DOCS / "style.css").read_text(encoding="utf-8")
    tail = css[css.index("/* The map card reads top to bottom"):]
    assert "grid-template-rows: auto auto auto auto 1fr" in tail
    assert ".map-card > main > #timeline { grid-column: 1; grid-row: 2; }" in tail
    assert ".map-card > main > #legend { grid-column: 1; grid-row: 3;" in tail
    assert ".map-card > main > aside#panel { grid-column: 2; grid-row: 1 / -1; }" in tail
    assert "body.force-list #legend { display: none; }" in tail
    assert re.search(r"@media \(max-width: 720px\) \{\s*#legend \{ display: none; \}", tail)


def test_address_bar_carries_the_view_and_section_links_land():
    """Links to a view (site QA 2026-11-30): every change of country, measure, basis, window, day, distribution,
    route or mode writes the view into the address with replaceState (never pushState), once the view a link
    asked for has been opened; the deploy self heal keeps it across its reload; the country panel has a Copy link
    button; and a link to a section the page draws from its data (#faq, #examples) scrolls there once the section
    is shown, unless the reader moved first. The pure helpers are checked in tests/app_smoke.js."""
    app = _app()
    def fn(name):
        m = re.search(r"\n  function %s\(.*?(?=\n  (?:function |var |/\*))" % re.escape(name), app, re.S)
        assert m, name
        return m.group(0)
    for name in ("selectCountry", "setDay", "setDistribution", "openView"):
        assert "writeUrl();" in fn(name), name
    controls = fn("bindControls")
    assert controls.count("writeUrl();") >= 3  # Measure and Basis, Window, Mode
    write = fn("writeUrl")
    assert "if (!urlReady) return;" in write and "history.replaceState(" in write and "setTimeout(" in write
    assert "pushState" not in app
    heal = fn("healReload")
    assert 'mergeQuery(location.search, ["v", "s"], d.query)' in heal
    apply = fn("applyUrlView")
    assert "urlReady = true;" in apply and apply.index("urlReady = true;") < apply.index("openView(d);")
    assert "C.BASES.indexOf(q.basis)" in apply and "routeList().concat(arrivalList())" in apply
    # A country link opens what a click wrote, outlines without an ISO code included, and Human-reviewed only
    # is followed only once a review is recorded (linkedCountry, linkedMode in tests/app_smoke.js).
    assert "linkedCountry(q.country," in apply and "state.outlineOnly" in apply
    assert "linkedMode(q.mode, reviewsRecorded())" in apply and 'q.mode === "reviewed"' not in apply
    assert "state.outlineOnly = " in fn("setupMap") and "reviewsRecorded()" in fn("renderNotices")
    assert "!readerMoved" in apply
    assert '["applyUrlView", applyUrlView], ["landOnHash", landOnHash]' in app
    assert 'id="panel-link"' in fn("renderPanel") and "copyViewLink(l)" in fn("bindClose")
    land = fn("landOnHash")
    assert "MutationObserver" in land and 'attributeFilter: ["hidden"]' in land and "readerMoved" in land and "LAND_WAIT_MS" in land


def test_methodology_has_contents_that_reach_every_part():
    """Methodology contents (site QA 2026-11-30): a list of the methodology's parts sits beside the text on wide
    screens and above it on narrow ones. Every link lands on an id inside the methodology, in page order; every
    definition paragraph with a bold lead, the differences from the original study and each block below them has
    a link; the definitions are grouped under headings; links to parts drawn from data are hidden with them
    (syncNav); and the part being read is marked (watchMethodToc, tocCurrent in tests/app_smoke.js)."""
    html = _html()
    sec = html[html.index('<section class="sec method" id="method">'):]
    sec = sec[:sec.index("</section>")]
    nav = re.search(r'<nav class="method-toc" aria-label="Methodology contents">(.*?)</nav>', sec, re.S)
    assert nav, "the methodology has its contents"
    targets = re.findall(r'<a href="#([\w-]+)">', nav.group(1))
    body = sec[nav.end():]
    at = []
    for t in targets:
        m = re.search(r'\sid="%s"' % re.escape(t), body)
        assert m, t + " is a part of the methodology"
        at.append(m.start())
    assert at == sorted(at), "the contents follow the page order"
    defs = body[body.index('<div class="defs">'):body.index('<div id="measure-method"')]
    leads = re.findall(r'<p id="([\w-]+)"><strong>', defs)
    assert len(re.findall(r"<p(?: id=\"[\w-]+\")?><strong>", defs)) >= 20
    for i in leads:
        assert i in targets or i == "study-differences", i
    # The four differences are set under their lead paragraph and need no link of their own.
    after = defs[defs.index('id="study-differences"'):]
    assert len(re.findall(r"<p><strong>", after)) == 4
    assert all(re.search(r'<p id="[\w-]+"><strong>', p) for p in re.findall(r"<p[^>]*><strong>[^<]*</strong>", defs[:defs.index('id="study-differences"')]))
    for t in ("study-differences", "archive-check", "measure-method", "method-notes-wrap", "technical-notes-wrap", "method-facts-title", "method-export", "m-distinction"):
        assert t in targets, t
    assert re.findall(r'<h3 class="defs-head">([^<]+)</h3>', defs) == ["What each label means", "How it is counted", "Known limits"]
    assert defs.index("The critical distinction is between unchecked state sourcing and independent journalism") < defs.index('id="m-provisional"')
    assert '<h3 id="method-facts-title">Figures at the last export</h3>' in body and '<h3 id="method-export">Export and citation</h3>' in body
    app = _app()
    assert ".method-toc a[href^='#']" in app[app.index("function syncNav"):]
    assert '["syncNav", syncNav], ["watchMethodToc", watchMethodToc]' in app
    css = (DOCS / "style.css").read_text(encoding="utf-8")
    assert ".method-toc li:has(> a[hidden]) { display: none; }" in css
    assert re.search(r"\.method-toc \{[^}]*position: sticky;", css)
    narrow = css[css.index(".method-layout { grid-template-columns: minmax(0, 1fr); }") - 40:]
    assert "@media (max-width: 1100px)" in narrow[:60] and "position: static;" in narrow[:600]


def test_methodology_reads_in_short_paragraphs_and_keeps_every_rule():
    """Site QA 2026-11-30 (clarity): the methodology's long parts are split so each paragraph carries one point
    and opens with it (state origin leads with its defining property, unchecked state sourcing with its rule, the
    provisional part with what provisional means), repetition is cut, and every rule, number and caveat stays.
    Foreign state ownership stakes, and the grouping rule of placements and underlying items with its over and
    under merging, each stay one paragraph, as a rule and its caveats are read together."""
    html = _html()
    defs = html[html.index('<div class="defs">'):html.index('<div id="measure-method"')]
    paras = [re.sub(r"<[^>]+>", "", p) for p in re.findall(r"<p[^>]*>(.*?)</p>", defs, re.S)]
    whole = ("Foreign state ownership stakes.", "Placements and underlying items.")
    long = [p[:40] for p in paras if len(p) > 1400 and not p.startswith(whole)]
    assert not long, long
    assert sum(1 for p in paras if len(p) > 1200) <= 4
    flat = re.sub(r"<[^>]+>", "", defs)
    for part in ("the words are the state's, written by it or to its order, and the receiving publication did not substantively alter them",
                 "Deciding to run a piece, or placing it on an opinion page, is not an alteration.",
                 "The codebook, the model prompt and the data files call this unverified relay.",
                 "a ministry spokesperson or Xinhua is the only authority for the fact",
                 "A factual claim asserts a fact about events, numbers or actions: what happened, how many, who did what.",
                 "That boundary is where classification error concentrates.",
                 "Provisional means not checked yet, never checked and failed.",
                 "relay_status in the CSV export", "stratified by language and, within each language, by the model's current category",
                 "a rerun below 0.7 withholds the counts", "kept only as history and neither supports nor withholds any count",
                 "would mix a measured quantity with an unmeasured one",
                 "Since 22 October 2026 undetermined placements are in no count, share or denominator",
                 "They never rejoin state origin", "marked not counted",
                 "Values above the cap sit in the darkest, overflow step", "on 60 evenly spaced dates once the timeline passes 60 days",
                 "a shade can stand for a different number from one week to the next",
                 "a step too narrow to hold a whole number is left out rather than printed twice",
                 "is kept but shown with a caution in the chart's table", "RT and Sputnik, stay under state",
                 "so it describes the assessed outlets, not every outlet", "also gives the rate per outlet",
                 "Until themes version 2026.09.4 only the first 800 characters", "should be checked by hand before a theme count is cited",
                 "After each of the two, older articles are tagged newest first over several exports",
                 "at most the 30 best ranked", "fewer than five outlets", "that share is a lower bound",
                 "carries a warning on every figure shown for it",
                 "so a sleeping laptop is never read as a decline", "except a random 2 percent kept permanently",
                 "Chinese-language diaspora media is not counted", "Placement counts never move with it."):
        assert part in flat, part
    # The distinction paragraph no longer repeats the factual claim rule that the unchecked part states.
    dist = re.search(r'<p id="m-distinction">(.*?)</p>', defs).group(1)
    assert "position, policy, warning" not in dist and "classification error" in dist
    # The undetermined route paragraph keeps the rule a reader needs together with its sentence on the study.
    routes = re.search(r'<p id="m-routes">(.*?)</p>', defs).group(1)
    assert routes.endswith("is undetermined and excluded from every category count.")
    for t in (defs,):
        assert not re.search("[\u2013\u2014]", t) and not re.search(r"Category [ABC]\b", t)


def test_ranked_list_draws_its_bars_and_keeps_figures_whole():
    """The ranked list draws a bar for every value: the bar is a block on a track every row shares (as an inline
    span its width and height were ignored and the column stood empty). Only a value is a length; a zero draws
    nothing and any other state a key square, so neither reads as a bigger figure than one article. The article
    count and its underlying items stack, each whole, and a screen reader hears both with their units. On a
    phone the bar takes the full width under the name and the figure."""
    app = _app()
    bars = app[app.index("function renderBars("):app.index("/* ------------------------------------------------------ who publishes it")]
    assert '<span class="bar-name">' in bars and '<span class="bar-track">' in bars
    assert 'r.fill === "value" ? \'<span class="bar" style="width:\' + w + \'%"></span>\'' in bars
    assert 'r.fill === "zero" ? \'\' : \'<span class="bar chip \' + cls + \'"></span>\'' in bars
    assert "nocoverage\" ? 100" not in bars
    assert '<span class="sr-only">, </span>' in bars
    assert 'esc(r.name + ", " + countText + (itemsText ? ", " + itemsText : "") + (warns.length ? ", data warning" : ""))' in bars
    css = (DOCS / "style.css").read_text(encoding="utf-8")
    tail = css[css.index("/* Ranked list rows (renderBars in app.js)."):]
    assert "#bars .bar-row .bar { display: block;" in tail
    assert "#bars .bar-row .items { display: block;" in tail
    assert ".sr-only { position: absolute; width: 1px; height: 1px;" in tail
    assert re.search(r'@media \(max-width: 560px\) \{\s*#bars \.bar-row, #bars\.per1000 \.bar-row \{ grid-template-columns: minmax\(0, 1fr\) auto 1\.2rem; grid-template-areas: "name num warn" "bar bar \.";', tail)


def test_map_card_says_it_is_loading_and_points_to_problems():
    """While the data files load, the map card says so under its controls and is marked busy, its controls dimmed,
    instead of an empty map that looks finished (site QA 2026-11-30). Once drawn the line goes away, unless a file
    did not arrive, part of the page could not be drawn, or the data is out of date; then it says so and links to
    Notes on these figures, which stays at the foot of the page."""
    html, app, css = _html(), _app(), (DOCS / "style.css").read_text(encoding="utf-8")
    card = html[html.index('<section id="map-card"'):html.index("</section>", html.index('<section id="map-card"'))]
    assert card.startswith('<section id="map-card" class="map-card" aria-label="Map" aria-busy="true">')
    status = re.search(r'<p id="load-status" class="load-status is-loading" role="status">(.*?)</p>', card)
    assert status, "the load status line sits in the map card"
    assert card.index('<div class="controls">') < card.index('id="load-status"') < card.index("<main>")
    assert '<span id="load-status-text">Loading the latest figures. The map, the ranked list and the country panel fill in once they arrive.</span>' in status.group(1)
    assert '<span class="ls-mark" aria-hidden="true"></span>' in status.group(1)
    # Without JavaScript the line would say loading for ever: it is hidden, and a note says what still reads.
    assert '<noscript><style>#load-status { display: none; }</style></noscript>' in html[:html.index("</head>")]
    assert re.search(r'<noscript><p class="load-status is-problem">[^<]*JavaScript[^<]*methodology below reads without it\.</p></noscript>', card)
    body = app[app.index("function renderLoadStatus"):app.index("function watchSlowLoad")]
    assert 'card.removeAttribute("aria-busy")' in body and 'a.href = "#page-notes"' in body and "box.hidden = !text" in body
    assert "quietLines(state.meta && state.meta.input_watch, countryName).length" in body, "quiet outlets alone never raise the line"
    load = app[app.index("  function loadAll() {"):app.index("  function loadAll() {") + 80]
    assert "watchSlowLoad();" in load, "the slow load line is armed when loading starts"
    init = app[app.index("  function init() {"):]
    assert init.count("renderLoadStatus()") == 2 and "state.loadError = true;" in init and "state.drawFailures = failed.length;" in init
    months = app[app.index("function ensureAllMonths"):app.index("function ensureAllMonths") + 1200]
    assert "renderLoadStatus();" in months, "a month that fails later is reported too"
    assert '.map-card[aria-busy="true"] > .controls .segment' in css and "pointer-events: none" in css
    assert "@media (prefers-reduced-motion: reduce) { .map-card > .load-status.is-loading .ls-mark { animation: none;" in css
    assert ".map-card > .load-status[hidden] { display: none; }" in css
    added = status.group(0) + css[css.index("/* Load status"):] + body
    assert "\u2014" not in added and "\u2013" not in added


def test_keyboard_focus_survives_redraws_and_follows_the_country():
    """Keyboard focus (site QA 2026-11-30): the ranked list and the country panel are drawn again whole, so Enter on a
    ranked list row, a Jump to the top 3 button, Close, Load every day or a country row of the theme grid used to drop
    the focus to the top of the page, and a disabled waiting button dropped it too. Each redraw now gives the focus
    back to what replaced the element that had it (the panel's choice is panelFocusAfter, checked in
    tests/app_smoke.js); Close pressed from the keyboard returns to the country's row when the list is on screen;
    opening a country from What we found or an unusual day on a wide screen moves the focus up with the page."""
    app = _app()
    def fn(name):
        m = re.search(r"\n  function %s\(.*?(?=\n  (?:function |var |/\*))" % re.escape(name), app, re.S)
        assert m, name
        return m.group(0)
    assert "focusPanelHeading();" in fn("revealPanel")
    focus = fn("focusQuietly")
    assert "preventScroll: true" in focus and 'node.setAttribute("tabindex", "-1")' in focus
    panel = app[app.index("  function renderPanel() {"):app.index("  function keepTableRoles(")]
    assert "var had = focusedIn(body), focusWas = had ? had.id || \"\" : null;" in panel
    # every way out of renderPanel gives the focus back: the empty panel, no entry, a coverage gap, a country
    assert panel.count("restorePanelFocus(focusWas);") == 4 and panel.count("return;") == 4
    assert panel.index("renderMini(iso, relay);") < panel.rindex("restorePanelFocus(focusWas);"), "the time series has its tabindex first"
    assert "loadAllBtn.disabled" not in panel and 'loadAllBtn.setAttribute("aria-disabled", "true")' in panel
    bars = fn("renderBars")
    assert "var hadFocus = focusedIn(el(\"bars\"));" in bars and "focusQuietly(barRow(focusIso))" in bars
    close = fn("bindClose")
    assert "ev.detail === 0" in close and "focusOpener(was)" in close
    assert "row.getClientRects().length" in fn("focusOpener")
    assert 'focusQuietly(document.querySelector("#theme-grid tbody th.c-country")' in app
    assert "focusPanelHeading();" in fn("openCountryFromFindings")
    listener = app[app.index('document.addEventListener("tracker:select"'):]
    assert "focusPanelHeading();" in listener[:500]
    daily = fn("exportDaily")
    assert '.disabled = true' not in daily and 'btn.setAttribute("aria-disabled", "true")' in daily
    css = (DOCS / "style.css").read_text(encoding="utf-8")
    assert 'button[aria-disabled="true"], button[aria-disabled="true"]:hover {' in css
    added = fn("focusQuietly") + fn("panelFocusAfter") + fn("focusOpener") + panel + bars + close + daily
    assert "\u2014" not in added and "\u2013" not in added


def test_country_panel_notes_say_each_thing_once_and_keep_their_caveats():
    """The country panel's notes were tightened (site QA 2026-11-30, clarity): each still carries its fact. The
    breakdown names the rows left out of its sum, the paywall note keeps both shares and the lower bound, the
    release section note keeps what a section never searched means, and the article list keeps that the waiting
    articles are no finding."""
    app = _app()
    flat = " ".join(app.split())
    assert '"Apart from the underlying items" + (k.Ap ? " and paid press release rows" : " rows") + ", which are parts of the rows above them, and the feed polls row, "' in flat
    assert ("Paywalled articles are never read, so they are in no count above and not in the share of China coverage. "
            "They still count in the denominator of the share of all news, which is every item the monitored outlets published, "
            "so that share is a lower bound here.") in flat
    assert "State origin placed in a section never searched cannot be found." in flat
    assert "<h3>The articles behind the count</h3>" in flat
    for part in ("each with the sentence or match that flagged it", "independent coverage follows",
                 "(official Chinese sourcing, a weak signature, or a near copy of a credited state item)",
                 "are shown for inspection only and are not a finding"):
        assert part in flat, part
    assert "further copies of one placement (a shared widget page, the same page stored twice, a numbered series), counted with it." in flat
    assert "Leaving out the underlying items rows" not in flat and "unjudged candidates first, then the rest" not in flat
    for t in ("Apart from the underlying items", "Paywalled articles are never read", "The articles behind the count"):
        line = next(l for l in app.splitlines() if t in l)
        assert "—" not in line and "–" not in line and not re.search(r"\b(we|We|our|Our)\b", line), t


def test_start_here_route_cards_land_on_the_view_shown_and_say_which_is_on():
    """Start here route cards (site QA 2026-12-01): a card set the route filter and scrolled to #map-wrap, which is
    hidden on a phone and under View, Ranked list, so the page did not move and the reader saw nothing happen while
    the ranked list far above changed. The card now moves the page to the view on screen (routeCardTarget in
    tests/app_smoke.js), the card of the route in force is marked and pressing it again shows every route
    (routeCardValue), the cards follow the Route select, links and the Measure row (syncRouteCards in syncMetric),
    a line says what a card does, and from the keyboard the focus goes to the Route select."""
    app = _app()
    def fn(name):
        m = re.search(r"\n  function %s\(.*?(?=\n  (?:function |var |/\*))" % re.escape(name), app, re.S)
        assert m, name
        return m.group(0)
    sel = fn("selectRouteCard")
    assert 'el("map-wrap")' not in sel and "routeCardTarget(shown(\"map-wrap\"), shown(\"bars-wrap\"))" in sel
    assert "getClientRects().length" in sel and "scrollIntoView" in sel
    assert "routeCardValue(sel.value, id" in sel and 'sel.dispatchEvent(new Event("change"));' in sel
    assert "if (fromKeyboard) focusQuietly(sel);" in sel
    cards = fn("renderRouteCards")
    assert 'aria-pressed="false"' in cards and "ev.detail === 0" in cards and "syncRouteCards();" in cards
    assert "Now filtering the map and the ranked list" in cards
    sync = fn("syncRouteCards")
    assert 'state.measure === "a"' in sync and 'state.route.kind === "route"' in sync and 'b.setAttribute("aria-pressed"' in sync
    assert "syncRouteCards();" in fn("syncMetric")
    html = (DOCS / "index.html").read_text(encoding="utf-8")
    hint = "Select a route to show it alone on the map and the ranked list; select it again to show every route."
    assert '<p class="sh-routes-hint">' + hint + "</p>" in html
    assert html.index('class="sh-routes-label"') < html.index('class="sh-routes-hint"') < html.index('id="sh-routes"')
    css = (DOCS / "style.css").read_text(encoding="utf-8")
    assert ".start-here .sh-route-on { display: none; }" in css and ".start-here .sh-route-card.active .sh-route-on { display: block;" in css
    added = sel + cards + sync + fn("routeCardValue") + fn("routeCardTarget") + hint
    assert "\u2014" not in added and "\u2013" not in added
    assert not re.search(r"\b(we|We|our|Our)\b", hint + "Now filtering the map and the ranked list")
    assert "Category A" not in added and "Category B" not in added and "Category C" not in added
