# Animation improvement plans

Audit date: 2026-11-26 · Repo commit: `c1640ae` · Scope: `static/css/style.css`
and `static/js/main.js` (generated `books_rendered/` and vendored Chart.js are
out of scope).

> **Working-tree note:** `static/css/style.css` and `static/js/main.js` had
> uncommitted animation changes when these plans were written, and the plans
> were executed against that working tree. The source changes remain uncommitted;
> commit them before the next session so the diff has a stable base.

## Plans

| # | Title | Severity | Status | Category |
| --- | --- | --- | --- | --- |
| 001 | Stop chart animations from replaying on theme changes | HIGH | DONE | Purpose, interruptibility, accessibility |
| 002 | Make the mobile nav drawer and submenus interruptible | HIGH | DONE | Interruptibility |
| 003 | Make reduced motion gentler, not dead | MEDIUM | DONE | Accessibility |
| 004 | Gate hover lifts and align card hover timing | MEDIUM | DONE | Accessibility, physicality, cohesion |
| 005 | Close the cite modal atomically | MEDIUM | DONE | Interruptibility, accessibility |

Executed 2026-11-26 in an isolated worktree, reviewed against
`review-animations/STANDARDS.md`, then applied to the working tree.
`uv run pytest -q -m "not e2e"` → 83 passed; full e2e → 32 passed.
Plan 004 received an execution-review amendment: reveal displacement moved to
`translate` so it no longer overrides the card hover `transform`.

## Recommended execution order

1. **005** — smallest change; closes the modal focus/inert window in 3 lines.
2. **002** — replaces the two mobile keyframe entrances with transitions.
3. **003** — rewrites the reduced-motion block; review with 004 because both
   touch hover behavior.
4. **004** — moves hover transforms into the gated media block and aligns timing.
5. **001** — chart theme/reduced-motion path, independent of the CSS work.

## Dependencies and interactions

- **002 + 003:** 002's drawer/submenu transitions live inside
  `@media (prefers-reduced-motion: no-preference)`, so 003's reduce block does
  not need to target them. Verify both after applying either order.
- **003 + 004:** 003 removes transform movement under reduce; 004 gates the
  normal-motion hovers. Apply 003 first, then 004, and run the reduced-motion
  feel check again. If 004 is applied first, 003 still overrides correctly.
  **004 amendment:** execution review added a reveal/`translate` separation so the
  reveal no longer overrides the card hover transform. Apply that amendment
  before verifying the hover timing.
- **003 + 005:** 003 restricts the reduced-motion `.modal` transition to
  opacity/colour/shadow; 005 removes `display` from the normal transition. Both
  make close atomic; no conflict.
- **001:** independent of all CSS plans. Its `chartMotionQuery` is JS-only.

## Global verification

Run after each plan:

```bash
uv run pytest -q -m "not e2e"
uv run pytest -q -m e2e -n 4 --dist worksteal
```

Then run the plan's feel check. Motion can be mechanically correct and still
feel wrong; use DevTools → Animations at 10% playback and re-check the next day.
