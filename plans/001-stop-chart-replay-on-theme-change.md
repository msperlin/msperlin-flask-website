# 001 — Stop chart animations from replaying on theme changes

- **Status**: DONE
- **Commit**: c1640ae
- **Severity**: HIGH
- **Category**: Purpose & frequency, interruptibility, accessibility
- **Estimated scope**: 1 file, ~25 lines in `static/js/main.js`

## Problem

Every theme toggle destroys and recreates every Chart.js instance:

```js
// static/js/main.js:34-40 — current
function applyTheme(theme) {
    root.setAttribute('data-theme', theme);
    syncThemeChrome(theme);
    // Charts follow the theme.
    destroyCharts();
    renderCharts();
}
```

Chart.js 4.4.1 is vendored at `static/js/vendor/chart.umd.min.js`. No config in
`app.py` or `static/js/main.js` sets `options.animation`, so each recreated chart
runs Chart.js's default **1000ms `easeOutQuart`** entrance. Toggling the theme
therefore blanks every canvas and replays a grow-from-zero animation for a pure
recolour. Rapid toggling replays it every time.

The site's CSS reduced-motion block cannot reach canvas animation. A user with
`prefers-reduced-motion: reduce` still gets the full chart entrance on first load
and on every theme toggle.

## Target

Make theme changes rebuild charts **without animation**, and make the first
render respect reduced motion while keeping a short, crisp entrance when motion
is allowed.

```js
// static/js/main.js:445-447 — add the query beside the chart state
var charts = {};
var palette = ['#1d4ed8', '#8b5cf6', '#06b6d4', '#f59e0b', '#10b981', '#ef4444'];
var chartMotionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');

function chartAnimation() {
    if (chartMotionQuery.matches) {
        return false;
    }
    return { duration: 300, easing: 'easeOutQuart' };
}
```

```js
// static/js/main.js:34-40 — target
function applyTheme(theme) {
    root.setAttribute('data-theme', theme);
    syncThemeChrome(theme);
    // Rebuild with the new colours but never replay the entrance animation.
    destroyCharts();
    renderCharts({ animate: false });
}
```

```js
// static/js/main.js:459 — target signature
function themedConfig(cfg, animate) {
    var dark = isDark();
    var accent = dark ? '#82aaff' : '#1d4ed8';
    var accent2 = dark ? '#6ea0ff' : '#3b82f6';
    var grid = dark ? 'rgba(255,255,255,0.08)' : 'rgba(15,23,42,0.08)';
    var tick = dark ? '#9fb0ca' : '#56617a';

    cfg.options = cfg.options || {};
    cfg.options.animation = animate === false
        ? false
        : (cfg.options.animation || chartAnimation());
    cfg.options.responsive = true;
    cfg.options.maintainAspectRatio = false;
    // ...keep the rest of the existing function unchanged...
}
```

```js
// static/js/main.js:511-528 — target
function renderCharts(options) {
    var animate = !options || options.animate !== false;
    if (typeof Chart === 'undefined') { return; }
    Chart.defaults.font.family = "'Inter', sans-serif";
    Chart.defaults.font.size = 12;

    document.querySelectorAll('script[type="application/json"][data-chart]').forEach(function (node) {
        var canvas = document.getElementById(node.getAttribute('data-chart'));
        if (!canvas || canvas.dataset.done || charts[canvas.id]) { return; }

        var cfg;
        try {
            cfg = JSON.parse(node.textContent);
        } catch (err) {
            return;
        }

        charts[canvas.id] = new Chart(canvas, themedConfig(cfg, animate));
        canvas.dataset.done = '1';
    });
}
```

The initial call in `init()` at `static/js/main.js:725` stays `renderCharts();`
so the first paint still gets the 300ms entrance when motion is allowed.

## Repo conventions to follow

- The file is a single IIFE using `var` and function declarations, not modules.
- `window.matchMedia` is already the pattern for motion/pointer decisions:
  `static/js/main.js:68-69`
  ```js
  var mobileNavQuery = window.matchMedia('(max-width: 1100px)');
  var hoverQuery = window.matchMedia('(hover: hover)');
  ```
- Chart state lives in the `charts` map and is torn down by `destroyCharts()` at
  `static/js/main.js:449-457`; keep that flow instead of introducing a new
  chart registry.
- The site's UI duration budget is under 300ms. Use exactly `300` here; do not
  copy the CSS token name into JS.

## Steps

1. In `static/js/main.js`, after `var palette = ...` (line 447), add
   `chartMotionQuery` and the `chartAnimation()` helper exactly as shown in the
   Target.
2. In `applyTheme()` (line 34), change `renderCharts();` to
   `renderCharts({ animate: false });` and update the comment.
3. Change `function themedConfig(cfg)` to `function themedConfig(cfg, animate)`
   and add the `cfg.options.animation = ...` line immediately after
   `cfg.options = cfg.options || {};`.
4. Change `function renderCharts()` to `function renderCharts(options)`, add
   `var animate = !options || options.animate !== false;` as the first line, and
   pass `animate` into `themedConfig(cfg, animate)`.
5. Leave `renderCharts();` in `init()` unchanged.

## Boundaries

- Only edit `static/js/main.js`.
- Do NOT edit `app.py`, the chart JSON payloads, or `static/js/vendor/chart.umd.min.js`.
- Do NOT attempt to recolour existing chart instances in place. The theme path
  stays a synchronous destroy/rebuild with animation disabled; that is the
  scoped fix.
- Do NOT add a `matchMedia` change listener. The preference is read at render
  time.
- Do NOT change the chart palette, fonts, grid, tooltip, or dataset logic.

## Verification

- **Mechanical**:
  - `uv run pytest -q -m "not e2e"` → all pass.
  - `uv run pytest -q -m e2e -n 4 --dist worksteal` → all pass.
- **Feel check**:
  - Open `/publications` (two charts) and toggle the theme three times quickly.
    The charts must recolour without a grow-from-zero animation or a visible
    one-second redraw.
  - Reload `/publications` with motion allowed. The charts may animate once for
    ~300ms, then stop.
  - In DevTools → Rendering → emulate `prefers-reduced-motion: reduce`, reload a
    chart page. The charts must appear fully drawn with no entrance animation.
  - Toggle the theme with reduced motion still enabled. The charts must recolour
    instantly.
- **Done when**: `options.animation` is `false` on every theme rebuild, the first
  render is 300ms or instant under reduced motion, and no chart regrows on a
  theme switch.
