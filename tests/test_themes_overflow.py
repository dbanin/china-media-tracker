"""Phone width overflow (review of 2026-10-22): at 375px the page scrolled sideways by 19px. The theme grid
already scrolls inside its own wrapper; the cause was the "N pairs, M originals" line under each speed bar,
which inherited white-space: nowrap inside a 4.5rem column. These static checks keep both from returning."""
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
CSS = (DOCS / "style.css").read_text(encoding="utf-8") + "\n" + (DOCS / "measures.css").read_text(encoding="utf-8")
HTML = (DOCS / "index.html").read_text(encoding="utf-8")


def media_blocks(css, max_px):
    """Bodies of every @media (max-width: Npx) block with N >= max_px (so they apply at phone width)."""
    out = []
    for m in re.finditer(r"@media\s*\(max-width:\s*(\d+)px\)\s*\{", css):
        if int(m.group(1)) < max_px:
            continue
        depth, i = 1, m.end()
        while depth and i < len(css):
            depth += {"{": 1, "}": -1}.get(css[i], 0)
            i += 1
        out.append(css[m.end():i - 1])
    return out


def rules(css, selector):
    return [body for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)
            if selector in [s.strip() for s in sel.split(",")]]


def test_speed_counts_wrap_at_phone_width():
    phone = "\n".join(media_blocks(CSS, 375))
    assert any(re.search(r"grid-template-columns:\s*1fr\s+[\d.]+rem", b) for b in rules(phone, "#copies-speed .sp-row")), \
        "the speed rows keep a fixed count column at phone width"
    assert any("nowrap" in b for b in rules(CSS, "#copies-speed .sp-n")), "the median stays on one line"
    assert any(re.search(r"white-space:\s*normal", b) for b in rules(phone, "#copies-speed .sp-n em")), \
        "the pairs and originals line must wrap inside the fixed column at phone width"


def test_theme_grid_scrolls_inside_its_wrapper():
    assert 'class="th-grid-wrap" id="theme-grid-wrap"><table class="th-grid" id="theme-grid">' in HTML
    assert any(re.search(r"overflow-x:\s*auto", b) for b in rules(CSS, ".th-grid-wrap"))
    assert any(re.search(r"grid-template-columns:\s*minmax\(0,\s*1fr\)", b) for b in rules(CSS, "#themes .th-body")), \
        "the grid column must be allowed to shrink below the table's width"
    assert 'class="th-scroll-hint"' in HTML and any("display: block" in b for b in rules(CSS, ".th-grid-wrap.scrolls + .th-scroll-hint"))


def test_wide_tables_pin_their_row_labels_and_take_the_focus():
    """Wide tables (site QA 2026-11-30): at phone width the theme grid and the measure tables scroll sideways. While
    one does, its first column (the country, outlet or term each row is about) stays pinned on the card's ground,
    the right edge fades until the end, and the wrapper is a named, focusable region so the keyboard can scroll it;
    app.js checks every wide table after each redraw (watchWideTables, wideTableState in tests/app_smoke.js)."""
    app = (DOCS / "app.js").read_text(encoding="utf-8")
    css = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    pinned = rules(css, ".m-table-wrap.scrolls tr > :first-child") + rules(css, ".th-grid-wrap.scrolls tr > :first-child")
    assert len(pinned) == 2 and all(re.search(r"position:\s*sticky", b) and re.search(r"left:\s*0", b) and "var(--card)" in b for b in pinned)
    assert any("mask-image" in b for b in rules(css, ".m-table-wrap.scrolls"))
    assert any("outline" in b for b in rules(css, ".m-table-wrap:focus-visible"))
    assert 'data-table-label="Theme counter grid" class="th-grid-wrap" id="theme-grid-wrap"' in HTML
    assert '["watchWideTables", watchWideTables]' in app
    sync = app[app.index("function syncWideTable("):app.index("function watchWideTables(")]
    assert 'setAttribute("tabindex", "0")' in sync and 'setAttribute("role", "region")' in sync and "wideTableLabel(wrap)" in sync


def test_country_panel_tables_fit_the_panel_at_every_width():
    """Country panel (site QA 2026-11-30): at phone width the breakdown squeezed its row labels to a word's width
    and broke them mid-word ("Underly ing", "throug h a"), and the eight column outlets table made the whole panel
    scroll sideways, text and all. Row labels are now row headers in the reading text's case; on a phone each
    breakdown row stacks its label over its figures, with table roles kept for screen readers; the outlets table
    scrolls inside its own wrapper with the outlet names pinned on the panel's ground."""
    app = (DOCS / "app.js").read_text(encoding="utf-8")
    css = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    panel = app[app.index("  function renderPanel() {"):app.index("  function keepTableRoles(")]
    assert '<table class="panel-breakdown"><thead><tr><td class="pb-corner"></td><th scope="col" class="num">All</th>' in panel
    assert "<tr><td>" not in panel and "<tr><th>" not in panel, "every panel table row opens with a row header"
    assert panel.count('<th scope="row"') >= 20
    assert 'keepTableRoles(body.querySelector(".panel-breakdown"));' in panel
    assert '<div class="m-table-wrap panel-table-wrap" data-table-label="\' + esc("Monitored outlets in " + name + ", table") + \'"><table class="panel-outlets"><thead>' in panel
    assert "'</tbody></table></div>';" in panel
    roles = app[app.index("  function keepTableRoles("):app.index("  function bindClose(")]
    for role in ('"table"', '"rowgroup"', '"row"', '"rowheader"', '"columnheader"', '"cell"'):
        assert role in roles, role
    assert any("text-transform: none" in b for b in rules(css, 'aside#panel th[scope="row"]'))
    assert any("var(--card-2)" in b and "background" in b for b in rules(css, "aside#panel .panel-table-wrap.scrolls tr > :first-child"))
    assert any("min-width: 9rem" in b for b in rules(css, 'aside#panel .panel-outlets th[scope="row"]'))
    phone = "\n".join(media_blocks(css, 375))
    assert any(re.search(r"display:\s*grid", b) and "repeat(4, minmax(0, 1fr))" in b for b in rules(phone, "aside#panel .panel-breakdown tr"))
    assert any("grid-column: 1 / -1" in b for b in rules(phone, 'aside#panel .panel-breakdown th[scope="row"]'))
    assert any("display: none" in b for b in rules(phone, "aside#panel .panel-breakdown .pb-corner"))
    assert any("min-width: 0" in b for b in rules(phone, "aside#panel .panel-table-wrap.scrolls .stake-note"))


def test_country_panel_lists_its_articles_a_page_at_a_time():
    """The panel's article list ran to 60 articles at once, about 17,000px on a phone, and cut the export's list
    without saying so. It now shows 20, a button opens 20 more (the keyboard moves to the first one shown), the
    number open is kept per country so a timeline step does not close them, and a line says how many of the
    list are shown and that the list samples the counts rather than listing them all."""
    app = (DOCS / "app.js").read_text(encoding="utf-8")
    arts = app[app.index("  function loadArticles(iso) {"):app.index("  /* -------------------------------------------------------------- timeline */")]
    assert "var ARTICLE_PAGE = 20;" in app and "arts.slice(0, 60)" not in arts
    assert "if (state.articlesShown.iso !== iso) state.articlesShown = {iso: iso, n: ARTICLE_PAGE};" in arts
    assert '<button type="button" class="pa-more" id="pa-more">Show \' + more + \' more</button>' in arts
    assert "articlesShownText(shown, arts.length)" in arts and "next.focus();" in arts
    assert "articlesShown: {}," in app
