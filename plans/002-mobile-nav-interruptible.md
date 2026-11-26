# 002 — Make the mobile nav drawer and submenus interruptible

- **Status**: DONE
- **Commit**: c1640ae
- **Severity**: HIGH
- **Category**: Interruptibility
- **Estimated scope**: 1 file, ~40 lines in `static/css/style.css`

## Problem

The mobile drawer and mobile submenus animate **in** with keyframes and close
with an instant `display: none`:

```css
/* static/css/style.css:1435-1465 — current */
.js nav > ul {
    display: none;
}

body.nav-open nav > ul {
    display: flex;
}

@media (prefers-reduced-motion: no-preference) {
    body.nav-open nav > ul {
        animation: nav-drop var(--dur-panel) var(--ease-drawer) both;
    }

    .dropdown.is-open > .dropdown-content {
        animation: nav-submenu-in var(--dur-ui) var(--ease-out) both;
    }
}

@keyframes nav-drop {
    from {
        opacity: 0;
        transform: translateY(-10px);
    }
}

@keyframes nav-submenu-in {
    from {
        opacity: 0;
        transform: translateY(-6px);
    }
}
```

```css
/* static/css/style.css:1503-1509 — current */
.js .dropdown-content {
    display: none;
}

.dropdown.is-open > .dropdown-content {
    display: flex;
}
```

The open state is a `@keyframes` animation with `both` fill, so reopening
mid-close restarts from `translateY(-10px)` / `opacity: 0` instead of reversing
from the current state. Closing removes the class and hits `display: none`
immediately, so the drawer vanishes rather than exits. The submenu has the same
defect.

## Target

Use CSS transitions with `@starting-style` and `display: allow-discrete`, the
same technique already used by the cite modal at
`static/css/style.css:1244-1294`. Keep the existing durations and curves
(`var(--dur-panel)` / `var(--ease-drawer)` for the drawer, `var(--dur-ui)` /
`var(--ease-out)` for submenus). Disable pointer events while closing so the
invisible drawer cannot catch taps.

Replace the first block (lines 1435-1465) with:

```css
/* static/css/style.css — inside @media (max-width: 1100px) */
.js nav > ul {
    display: none;
    opacity: 0;
    transform: translateY(-10px);
    pointer-events: none;
}

body.nav-open nav > ul {
    display: flex;
    opacity: 1;
    transform: none;
    pointer-events: auto;
}

@media (prefers-reduced-motion: no-preference) {
    .js nav > ul {
        transition-property: opacity, transform, display;
        transition-duration: var(--dur-panel);
        transition-timing-function: var(--ease-drawer);
        transition-behavior: allow-discrete;
    }

    @starting-style {
        body.nav-open nav > ul {
            opacity: 0;
            transform: translateY(-10px);
        }
    }
}
```

Replace the second block (lines 1503-1509) with:

```css
/* static/css/style.css — inside @media (max-width: 1100px) */
.js .dropdown-content {
    display: none;
    opacity: 0;
    transform: translateY(-6px);
    pointer-events: none;
}

.dropdown.is-open > .dropdown-content {
    display: flex;
    opacity: 1;
    transform: none;
    pointer-events: auto;
}

@media (prefers-reduced-motion: no-preference) {
    .js .dropdown-content {
        transition-property: opacity, transform, display;
        transition-duration: var(--dur-ui);
        transition-timing-function: var(--ease-out);
        transition-behavior: allow-discrete;
    }

    @starting-style {
        .dropdown.is-open > .dropdown-content {
            opacity: 0;
            transform: translateY(-6px);
        }
    }
}
```

Delete the `@keyframes nav-drop` and `@keyframes nav-submenu-in` blocks entirely.

## Repo conventions to follow

- The modal already uses `@starting-style` + `transition-behavior: allow-discrete`
  for an enter/exit pair: `static/css/style.css:1244-1294`. Imitate that shape.
- Motion durations and curves are tokens: `--dur-panel` 260ms, `--dur-ui` 200ms,
  `--ease-drawer`, `--ease-out` (`static/css/style.css:67-76`).
- All new motion stays behind `@media (prefers-reduced-motion: no-preference)` so
  reduced-motion users get an instant open/close.
- The existing mobile `.dropdown-content` rule at `static/css/style.css:1490-1501`
  already resets the desktop popover styling; do not remove it.

## Steps

1. In the `@media (max-width: 1100px)` block, replace the `.js nav > ul` and
   `body.nav-open nav > ul` rules with the Target version, including
   `pointer-events`.
2. Replace the nested `@media (prefers-reduced-motion: no-preference)` block at
   lines 1443-1451 with the transition + `@starting-style` version. Do not keep
   the `animation:` declarations.
3. Delete both `@keyframes` blocks at lines 1453-1465.
4. Replace the `.js .dropdown-content` / `.dropdown.is-open > .dropdown-content`
   pair at lines 1503-1509 with the Target version.
5. Add the submenu transition + `@starting-style` block immediately after it.
6. Confirm no `animation: nav-` or `@keyframes nav-` remains.

## Boundaries

- Only edit the `@media (max-width: 1100px)` section of `static/css/style.css`.
- Do NOT change desktop dropdown rules, the modal, JS, or markup.
- Do NOT add a JS exit class; the CSS transition owns open and close.
- Do NOT change `--dur-panel`, `--dur-ui`, `--ease-drawer`, or `--ease-out`.
- Do NOT fix the global reduced-motion block here; that is plan 003.

## Verification

- **Mechanical**:
  - `uv run pytest -q -m "not e2e"` → all pass.
  - `uv run pytest -q -m e2e -n 4 --dist worksteal -k "mobile_nav"` → pass.
- **Feel check** on a 390px-wide viewport:
  - Open the hamburger. The drawer drops in over ~260ms on the drawer curve.
  - Close it. It must slide/fade out, not vanish.
  - Open, close, and reopen within ~100ms. The drawer must reverse from its
    current position, never jump back to `-10px` from the top.
  - Open a mobile submenu, close it, and reopen quickly. Same reversal.
  - While the drawer is closing, tap where a link was. Nothing should activate
    (pointer events are disabled).
  - Emulate `prefers-reduced-motion: reduce`. Open and close must be instant with
    no slide.
- **Done when**: no `@keyframes nav-*` remains, closing animates, rapid toggles
  reverse from the current state, and invisible closing links are not clickable.
