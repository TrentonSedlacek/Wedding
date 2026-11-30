"""Builds a copy of the dashboard that runs without the artifact store, for sharing.

Writes two versions of the same page:
  dashboard/share/wedding-venue-census.html  one file, data and d3 inside; opens in any browser, offline
  dashboard/share/artifact/index.html        a plain artifact page that reads data/*.json beside it

The page's own code (dashboard/index.html) runs unchanged apart from a few text swaps below. A small
stand-in for the dashboard runtime (dash.calc, dash.draw, dash.params and the rest) runs the page's
calculations and drawings in the browser. The shortlist and notes are kept in the viewer's own browser.

Run from the repo root: python3 scripts/share_build.py path/to/d3.min.js (d3 7.9.0, for the one-file copy).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D3_CDN = "https://cdnjs.cloudflare.com/ajax/libs/d3/7.9.0/d3.min.js"
TITLE = "Wedding Venue Census"

page = (ROOT / "dashboard" / "index.html").read_text()

# Text swaps for the shared copy. Each must match once, so a change to the page fails loudly here.
SWAPS = [
    # Saving goes to this browser instead of the artifact store.
    ("await claude.use('db')", "await wvLocal.use('db')"),
    # Anyone can mark places, so there is no Trenton or Kim choice.
    ('<label class="wv-field" for="wv-who">I am\n          <select id="wv-who" class="dash-select wv-who"><option value="Trenton">Trenton</option><option value="Kim">Kim</option></select>\n        </label>',
     '<select id="wv-who" class="dash-select wv-who" hidden><option value="You">You</option></select>'),
    ("let who = 'Trenton';", "let who = 'You';"),
    ("if (saved === 'Trenton' || saved === 'Kim') who = saved;", "if (saved === 'You') who = saved;"),
    ('<ul class="wv-list" data-draw="shortlist" data-source="shortlist"></ul>',
     '<p class="wv-small">Your shortlist and notes stay in this browser on this device. Nobody else sees them.</p>\n'
     '    <ul class="wv-list" data-draw="shortlist" data-source="shortlist"></ul>'),
]
for old, new in SWAPS:
    if page.count(old) != 1:
        sys.exit(f"swap did not match exactly once: {old[:60]!r}")
    page = page.replace(old, new)
# The not-saved message names edit access, which a shared copy does not use.
start = page.index('<span class="wv-small" id="wv-unsaved" hidden>')
end = page.index("</span>", start)
page = page[:start] + '<span class="wv-small" id="wv-unsaved" hidden>Not saved. This browser is not letting the page store anything (a private window can do that).' + page[end:]
# Loading placeholders: an ellipsis instead of a long dash.
page = page.replace("—", "…")

THEME = """
<style>
/* Tokens the dashboard runtime normally supplies. Layout: one centered column, the page's own grid inside. */
:root {
  --color-bg: #fbfaf7; --color-panel: #f1eee8; --color-fg: #22201c; --color-fg-muted: #67625a;
  --color-border-line: #dcd7ce; --color-ok: #2e7a47; --color-warn: #b06a00; --color-bad: #b3261e;
  --chart-1: #2f6a98; --chart-2: #b8742a; --chart-3: #5f8a4a;
  --cds-chart-grid: #e6e2da; --cds-chart-axis: #8c867c; --cds-chart-muted: #b9b3a8; --cds-chart-reference: #57524a;
  --cds-text-secondary: #67625a; --cds-surface-popover: #ffffff; --cds-border: #d2ccc2;
  --cds-shadow-popover: 0 6px 20px rgba(40, 32, 20, 0.14);
  --cds-gap-xs: 4px; --cds-gap-sm: 8px; --cds-gap-md: 12px; --cds-gap-lg: 16px; --cds-gap-xl: 24px;
  --cds-pad-md: 12px; --cds-pad-lg: 16px; --cds-radius: 6px; --cds-font-weight-medium: 500;
  --cds-font-size-caption: 12px; --cds-font-size-body: 15px; --cds-font-size-heading: 18px; --cds-font-size-title: 30px;
  --font-anthropic-sans: system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  --font-anthropic-serif: "Iowan Old Style", Georgia, "Times New Roman", serif;
}
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {
  --color-bg: #171614; --color-panel: #23211e; --color-fg: #ece8e1; --color-fg-muted: #a59f95;
  --color-border-line: #3a3632; --color-ok: #5cb87a; --color-warn: #e0a24a; --color-bad: #ef6b62;
  --chart-1: #6fa8d6; --chart-2: #e0a060; --chart-3: #93bd7a;
  --cds-chart-grid: #2e2b27; --cds-chart-axis: #8a847a; --cds-chart-muted: #5d5850; --cds-chart-reference: #c9c3b8;
  --cds-text-secondary: #a59f95; --cds-surface-popover: #2a2724; --cds-border: #45403a;
  --cds-shadow-popover: 0 6px 20px rgba(0, 0, 0, 0.5); color-scheme: dark;
} }
:root[data-theme="dark"] {
  --color-bg: #171614; --color-panel: #23211e; --color-fg: #ece8e1; --color-fg-muted: #a59f95;
  --color-border-line: #3a3632; --color-ok: #5cb87a; --color-warn: #e0a24a; --color-bad: #ef6b62;
  --chart-1: #6fa8d6; --chart-2: #e0a060; --chart-3: #93bd7a;
  --cds-chart-grid: #2e2b27; --cds-chart-axis: #8a847a; --cds-chart-muted: #5d5850; --cds-chart-reference: #c9c3b8;
  --cds-text-secondary: #a59f95; --cds-surface-popover: #2a2724; --cds-border: #45403a;
  --cds-shadow-popover: 0 6px 20px rgba(0, 0, 0, 0.5); color-scheme: dark;
}
html, body { background: var(--color-bg); color: var(--color-fg); }
body { margin: 0; font: 15px/1.5 var(--font-anthropic-sans); }
.wv-shell { max-width: 1080px; margin: 0 auto; padding-block: 24px 48px;
  padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); }
[hidden] { display: none !important; }
button, input, select, textarea { font: inherit; color: inherit; }
.dash-select { background: var(--color-bg); color: var(--color-fg); border: 1px solid var(--color-border-line);
  border-radius: var(--cds-radius); padding: 6px 8px; }
.wv-shared-note { margin-top: 32px; color: var(--color-fg-muted); font-size: 12px; }
</style>
"""

SHIM = """
<script>
/* Stand-in for the dashboard runtime: runs the page's calculations and drawings in this browser. */
(function () {
  const DEFAULTS = { guests: 150, scope: 'weddings', type: '', drive: 60, catering: '', q: '', venue: '', sort: 'seated' };
  const params = { ...DEFAULTS };
  const calcs = [], draws = {}, onDatas = [], values = {}, status = {};
  let version = 0, queued = false, drawQueued = false;
  const KEY = 'wv-shortlist';
  const readMarks = () => { try { return JSON.parse(localStorage.getItem(KEY) || '[]'); } catch (e) { return []; } };
  const schedule = () => { if (!queued) { queued = true; setTimeout(run, 0); } };
  window.dash = {
    colors: ['var(--chart-1)', 'var(--chart-2)', 'var(--chart-3)'],
    params: () => ({ ...params }),
    setParams: (p) => { for (const k in p) params[k] = p[k] == null ? '' : p[k]; schedule(); },
    resetParams: () => { Object.assign(params, DEFAULTS); schedule(); },
    calc: (id, o) => { calcs.push([id, o]); },
    draw: (name, fn) => { draws[name] = fn; },
    onData: (fn) => { onDatas.push(fn); },
    data: (id) => (id in values ? { status: 'ok', data: values[id] } : { status: status[id] || 'loading', data: [] }),
    setLink: (tab) => { try { history.replaceState(null, '', '#' + tab); } catch (e) { /* the frame may refuse */ } schedule(); },
    loader: () => {}, refresh: () => {},
  };
  // Shortlist and notes: one list in this browser's storage. A write that storage refuses throws, and the page says it was not saved.
  window.wvLocal = { use: async () => ({ doc: (path) => ({ set: async (row) => {
    const id = path.split('/').pop();
    const list = readMarks().filter((m) => m.id !== id);
    list.push({ id, ...row });
    localStorage.setItem(KEY, JSON.stringify(list));
    values.shortlist = list;
    schedule();
  } }) }) };
  function drawVisible() {
    drawQueued = false;
    for (const [name, fn] of Object.entries(draws)) {
      document.querySelectorAll('[data-draw="' + name + '"]').forEach((el) => {
        if (el.closest('[hidden]') || el.__wv === version) return;
        el.__wv = version;
        try { if (typeof fn === 'function') fn(el); else { if (!el.__wvs) el.__wvs = fn.mount(el); fn.update(el, el.__wvs); } }
        catch (e) { console.error('drawing ' + name, e); }
      });
    }
  }
  function run() {
    queued = false; version += 1;
    for (const [id, o] of calcs) {
      try { values[id] = o.fn(...o.inputs.map((i) => values[i])); delete status[id]; }
      catch (e) { delete values[id]; status[id] = 'error'; console.error('calc ' + id, e); }
    }
    for (const f of onDatas) { try { f(); } catch (e) { console.error(e); } }
    drawVisible();
  }
  // A panel that becomes visible (a tab, the details view) gets drawn then.
  new MutationObserver(() => { if (!drawQueued) { drawQueued = true; requestAnimationFrame(drawVisible); } })
    .observe(document.documentElement, { attributes: true, attributeFilter: ['hidden'], subtree: true });
  // The runtime hands nested values in a row to the page as JSON text; do the same.
  const asRuntime = (rows) => rows.map((r) => Object.fromEntries(Object.entries(r).map(([k, v]) => [k, v && typeof v === 'object' ? JSON.stringify(v) : v])));
  window.wvBoot = async (load) => {
    values.shortlist = readMarks();
    schedule();
    for (const id of ['venues', 'counties', 'coverage']) {
      try { const rows = await load(id); values[id] = id === 'venues' ? asRuntime(rows) : rows; }
      catch (e) { status[id] = 'error'; console.error('loading ' + id, e); }
    }
    schedule();
  };
})();
</script>
"""

NOTE = '<p class="wv-shared-note">A shared copy of the census, made Nov 30, 2026. Capacities and prices are as each place listed them.</p>'


def inline_json(obj):
    return json.dumps(obj, separators=(",", ":")).replace("</", "<\\/")


def build_file(d3_path):
    d3 = Path(d3_path).read_text()
    data = "".join(
        f'<script type="application/json" id="wv-{k}">{inline_json(json.loads((ROOT / "dashboard" / f"{k}.json").read_text()))}</script>\n'
        for k in ("venues", "counties", "coverage"))
    boot = "<script>wvBoot(async (id) => JSON.parse(document.getElementById('wv-' + id).textContent));</script>"
    return ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1, viewport-fit=cover\">\n"
            f"<title>{TITLE}</title>\n{THEME}<script>{d3}</script>\n{SHIM}</head>\n<body>\n<div class=\"wv-shell\">\n"
            f"{page}\n{NOTE}\n</div>\n{data}{boot}\n</body>\n</html>\n")


def build_artifact():
    boot = "<script>wvBoot(async (id) => { const r = await fetch('data/' + id + '.json'); if (!r.ok) throw new Error(r.status); return r.json(); });</script>"
    return (f"<title>{TITLE}</title>\n<meta name=\"claude:viewport-fit-sides\" content=\"cover\">\n{THEME}"
            f"<script src=\"{D3_CDN}\"></script>\n{SHIM}<div class=\"wv-shell\">\n{page}\n{NOTE}\n</div>\n{boot}\n")


if __name__ == "__main__":
    out = ROOT / "dashboard" / "share"
    (out / "artifact").mkdir(parents=True, exist_ok=True)
    (out / "wedding-venue-census.html").write_text(build_file(sys.argv[1]))
    (out / "artifact" / "index.html").write_text(build_artifact())
    for f in ("wedding-venue-census.html", "artifact/index.html"):
        print(f, round((out / f).stat().st_size / 1e6, 2), "MB")
