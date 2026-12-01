import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_frontend_smoke():
    r = subprocess.run(["node", str(ROOT / "tests" / "frontend_smoke.js")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_measures_smoke():
    """docs/measures.js and every docs/m_<id>.js (tests/measures_smoke.js, and each tests/smoke_m_<id>.js)."""
    for f in [ROOT / "tests" / "measures_smoke.js"] + sorted((ROOT / "tests").glob("smoke_m_*.js")):
        r = subprocess.run(["node", str(f)], capture_output=True, text=True)
        assert r.returncode == 0, f.name + ": " + r.stdout + r.stderr


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_scale_windows_smoke():
    """The map's and theme grid's pooled color scales slide one window along the days instead of summing
    each of up to 60 windows afresh, and give the same scale (tests/smoke_scale_windows.js)."""
    r = subprocess.run(["node", str(ROOT / "tests" / "smoke_scale_windows.js")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_scale_caps_do_not_sum_each_window_afresh():
    """Summing 60 windows of 30 days afresh held the page for about a third of a second on load and on every
    switch of measure, basis, route or mode; both caps read the days once through the sliding helpers."""
    compute = (ROOT / "docs" / "compute.js").read_text(encoding="utf-8")
    for name, helper, fresh in (("scaleCap", "slidingCounts(months, windowDays)", "aggregateWindow("),
                                ("themeScaleCap", "slidingThemes(months, windowDays)", "aggregateThemes(")):
        start = compute.index("function " + name + "(")
        nxt = re.search(r"\n  function \w+\(", compute[start + 1:])
        body = compute[start:start + 1 + nxt.start()]
        assert helper in body and fresh not in body, name


MEASURE_IDS = ("alteration", "speed", "doctrine", "spikes", "calendar", "engagement", "syndication", "exposure")


def test_static_files_present():
    for f in ("index.html", "app.js", "compute.js", "style.css", "vendor/d3.v7.min.js", "vendor/topojson-client.min.js",
              "vendor/countries-110m.json", "vendor/iso3166.json"):
        assert (ROOT / "docs" / f).exists(), f


def test_no_dashes_in_interface_prose():
    """Repository prose rule: no em dashes or en dashes, in the page, every script and stylesheet in docs,
    the README and the changelog."""
    files = [ROOT / "docs" / "index.html", ROOT / "README.md", ROOT / "CHANGELOG.md"]
    files += sorted((ROOT / "docs").glob("*.js")) + sorted((ROOT / "docs").glob("*.css"))
    for f in files:
        text = f.read_text(encoding="utf-8")
        assert "\u2014" not in text and "\u2013" not in text, f.name


def test_measure_files_present():
    """The research measures' shared script and stylesheet, and one script per measure in sources/measures.yaml."""
    import yaml
    ids = [m["id"] for m in yaml.safe_load((ROOT / "sources" / "measures.yaml").read_text(encoding="utf-8"))]
    assert tuple(ids) == MEASURE_IDS
    for f in ["measures.js", "measures.css"] + ["m_%s.js" % i for i in ids]:
        assert (ROOT / "docs" / f).exists(), f
    css = (ROOT / "docs" / "measures.css").read_text(encoding="utf-8")
    for i in ("shared",) + MEASURE_IDS:
        assert css.count("/* ==== BEGIN %s ==== */" % i) == 1 and css.count("/* ==== END %s ==== */" % i) == 1, i


def test_measure_sections_present():
    """Each measure's section shell is in the page, hidden until its measure is on, with its kicker,
    heading, intro and body, and the slots measures.js fills (SLOTS) exist."""
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    for sec in ("copies", "doctrine", "engagement", "syndication", "exposure"):
        m = re.search(r'<section id="%s"[^>]*>(.*?)</section>' % sec, html, re.S)
        assert m, sec
        assert " hidden" in m.group(0).split(">", 1)[0], sec + " starts hidden"
        body = m.group(1)
        for part in ('class="th-kicker"', 'id="%s-title"' % sec, 'id="%s-intro"' % sec, 'id="%s-body"' % sec):
            assert part in body, sec + ": " + part
    for anchor in ('id="copies-alteration"', 'id="copies-speed"', 'id="findings-measures"', 'id="findings-spikes"',
                   'id="measure-method"', 'id="measure-method-body"'):
        assert anchor in html, anchor
    themes = re.search(r'<section id="themes".*?</section>', html, re.S).group(0)
    assert 'id="findings-spikes"' in themes, "the unusual days slot sits under the theme chart"
    method = re.search(r'<section class="sec method" id="method">.*?</section>', html, re.S).group(0)
    assert 'id="measure-method"' in method
    js = (ROOT / "docs" / "measures.js").read_text(encoding="utf-8")
    for slot in re.findall(r'"([a-z-]+)"', js[js.index("var SLOTS"):js.index(";", js.index("var SLOTS"))]):
        if slot not in MEASURE_IDS:
            assert 'id="%s"' % slot in html, slot
    # Scripts in order: compute, measures, each measure, then app.
    order = re.findall(r'<script src="([a-z_]+)\.js\?v=\d+"></script>', html)
    assert order[0] == "compute" and order[1] == "measures" and order[-1] == "app", order
    # Display modules that are not measures (copies_map.js, the copies world map) may sit among them.
    assert sorted(o for o in order[2:-1] if o.startswith("m_")) == sorted("m_" + i for i in MEASURE_IDS), order


def test_reader_sections_present():
    """The reader-facing sections built from content.json and examples.json: each has a stable
    anchor in the page even when its data has not arrived, so the render functions in app.js have
    somewhere to hide the section rather than nothing to find."""
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    for anchor in ('id="findings-box"', 'id="start-here"', 'id="sh-categories"', 'id="sh-routes"',
                   'id="examples"', 'id="examples-list"', 'id="faq"', 'id="faq-list"',
                   'id="technical-notes-wrap"', 'id="technical-notes"', 'id="bars-caption"', 'id="cta-line"'):
        assert anchor in html, anchor


def test_asset_versions_match():
    """style.css, measures.css, compute.js, measures.js, every m_<id>.js and app.js are always requested
    with the same cache-busting version, and content.json (fetched from app.js, not linked in the page)
    carries the same number."""
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    local = ["style.css", "measures.css", "compute.js", "measures.js", "app.js"]
    local += [f.name for f in sorted((ROOT / "docs").glob("m_*.js"))]
    for f in local:
        assert re.search(r'(?:src|href)="%s\?v=\d+"' % re.escape(f), html), f + " is linked with a version"
    versions = set(re.findall(r'\.(?:css|js)\?v=(\d+)', html))
    assert len(versions) == 1, "style.css, compute.js and app.js should share one version: " + str(versions)
    app_js = (ROOT / "docs" / "app.js").read_text(encoding="utf-8")
    m = re.search(r'ASSET_VERSION\s*=\s*"(\d+)"', app_js)
    assert m and m.group(1) == next(iter(versions)), "content.json's fetched version should match the asset version"


def test_top10_block_present():
    """The Top 10 countries block sits under What we found, after the findings sentences, with a heading, a
    real ordered list and a notes slot; its text lives in content.json (top10), dash free and without the
    internal category letters; app.js fills it from C.topCountriesInWindow over the map's own 30 day
    aggregate under both distributions, and each row is a button that opens the country."""
    import json
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    overview = re.search(r'<section id="overview".*?</section>', html, re.S).group(0)
    for anchor in ('id="top10"', 'id="top10-title"', 'id="top10-sub"', 'id="top10-head"', '<ol id="top10-list"', 'id="top10-notes"'):
        assert anchor in overview, anchor
    assert overview.index('id="findings-box"') < overview.index('id="top10"')
    assert 'id="findings-measures"' not in overview, "the unusual days moved under the theme chart"
    assert re.search(r'<h3 id="top10-title"', overview)
    assert re.search(r'<div id="top10"[^>]*\shidden', overview), "the block starts hidden"
    t = json.loads((ROOT / "docs" / "content.json").read_text(encoding="utf-8"))["top10"]
    for key in ("title", "title_window", "lede", "head_country", "head_count", "head_share", "share_note", "tie_note",
                "tied_beyond", "tied_beyond_many", "worldwide", "loading", "empty", "missing_month"):
        assert t.get(key), key
    text = json.dumps(t, ensure_ascii=False)
    assert "\u2014" not in text and "\u2013" not in text and not re.search(r"Category [ABC]", text)
    assert t["worldwide"].startswith("Not a country, so not ranked: worldwide distribution") and "{n}" in t["worldwide"]
    assert "{end}" in t["title_window"]
    app = (ROOT / "docs" / "app.js").read_text(encoding="utf-8")
    body = app[app.index("function renderTop10()"):]
    body = body[:body.index("\n  }\n")]
    assert 'C.topCountriesInWindow(C.aggregateWindow(state.months, lastDay, TOP10_DAYS, "both")' in body
    assert "lastCompleteDay()" in body and "demandMonths(lastDay, TOP10_DAYS)" in body
    assert '<button type="button" class="t10-row"' in body and "openCountryFromFindings" in body
    assert "var TOP10_DAYS = 30, TOP10_ROWS = 10" in app
    assert "try { renderTop10(); }" in app[app.index("function renderFindings()"):]
    css = (ROOT / "docs" / "style.css").read_text(encoding="utf-8")
    assert ".t10-row" in css and "min-height: 44px" in css[css.index(".t10-row {"):] and ".t10-row:focus-visible" in css
