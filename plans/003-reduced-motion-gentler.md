# 003 — Make reduced motion gentler, not dead

- **Status**: DONE
- **Commit**: c1640ae
- **Severity**: MEDIUM
- **Category**: Accessibility
- **Estimated scope**: 1 file, ~50 lines in `static/css/style.css`

## Problem

The reduced-motion block zeroes every transition on the site:

```css
/* static/css/style.css:2214-2235 — current */
@media (prefers-reduced-motion: reduce) {

    html {
        scroll-behavior: auto;
    }

    *,
    *::before,
    *::after {
        animation-duration: 0.001ms !important;
        animation-iteration-count: 1 !important;
        transition-duration: 0.001ms !important;
    }

    .js .reveal {
        opacity: 1;
        transform: none;
    }

    .theme-toggle svg {
        transform: none !important;
    }
}
```

Reduced motion means fewer and gentler animations, not zero. The current rule
removes useful colour/opacity feedback entirely, while leaving hover transforms
in place, so card lifts become instant position jumps instead of being removed.
It also fails to neutralise transform-based hover motion:
`static/css/style.css:605-608`, `:706-709`, `:915-918`, `:1169-1172`,
`:1761-1764`.

## Target

Keep the CSS-animation kill switch (entrances may go instant), remove the global
transition kill, and replace it with targeted rules that:
- remove transform/position movement,
- keep short opacity/colour/shadow feedback,
- preserve the existing reveal and scroll-behavior resets.

Replace the entire block above with:

```css
/* static/css/style.css — target */
@media (prefers-reduced-motion: reduce) {

    html {
        scroll-behavior: auto;
    }

    *,
    *::before,
    *::after {
        animation-duration: 0.001ms !important;
        animation-iteration-count: 1 !important;
        scroll-behavior: auto !important;
    }

    .js .reveal {
        opacity: 1;
        transform: none;
        transition: none;
    }

    .js .hero.is-visible .profile-photo,
    .js .hero.is-visible .bio {
        animation: none !important;
    }

    .theme-toggle svg {
        transform: none !important;
    }

    /* Keep colour/opacity feedback; drop movement and layout transitions. */
    a,
    button,
    .item-card,
    .card,
    .stat-card,
    .service-card,
    .search-result,
    .dropdown-content,
    .dropdown-caret,
    .modal,
    .modal-content,
    .theme-toggle svg,
    .skip-link,
    .stars-inner,
    .tag-pill,
    .bio .links a {
        transition-property: opacity, color, background-color, border-color, box-shadow;
        transition-duration: 120ms !important;
        transition-timing-function: var(--ease-out) !important;
    }

    .mcp-accordion details::details-content {
        transition: none !important;
    }

    /* Remove the movement those transforms expressed. */
    .cta-button:hover,
    .item-card:hover,
    .card:hover,
    .stat-card:hover,
    .service-card:hover,
    .search-result:hover,
    .tag-pill:hover,
    .bio .links a:hover,
    .item-card:hover .publication-image img,
    .item-card:hover .book-image img,
    .card:hover img {
        transform: none !important;
    }

    .cta-button:active,
    .copy-btn:active,
    .cite-btn:active,
    .install-btn:active,
    .pub-clear:active,
    .theme-toggle:active,
    .nav-toggle:active,
    .search-link:active {
        transform: none !important;
    }

    .js .reveal h2::after {
        transform: none !important;
        transition: none !important;
    }
}
```

## Repo conventions to follow

- Tokens live at `static/css/style.css:67-76`; use `--ease-out`.
- Normal motion is already gated behind `@media (prefers-reduced-motion: no-preference)`
  for the hero (`:782`), reveal heading rule (`:210`), cover zoom (`:663`), and
  accordion (`:2413`). Do not duplicate those gates.
- The press-feedback group is at `static/css/style.css:2200-2209`; the reduced
  block mirrors its selectors so movement is removed consistently.
- Do not add JS. This is a CSS preference override.

## Steps

1. Replace the block at `static/css/style.css:2214-2235` with the Target block.
2. Keep the `animation-duration` kill switch, but remove the global
   `transition-duration: 0.001ms !important;` line.
3. Keep `.js .reveal` visible with `transform: none`.
4. Add the targeted `transition-property` allow-list and the transform
   neutralisers exactly as shown.
5. Confirm the block still closes before the Search highlight section.

## Boundaries

- Only edit the `@media (prefers-reduced-motion: reduce)` block in
  `static/css/style.css`.
- Do NOT change normal-motion rules, JS, markup, or the `@media (prefers-reduced-motion: no-preference)`
  blocks.
- Do NOT remove `animation-duration: 0.001ms !important` for all elements; that
  is the intentional entrance kill.
- Do NOT touch the accordion exception outside the reduced block.
- Do NOT change the press-feedback group at `:2200-2209`.

## Verification

- **Mechanical**:
  - `uv run pytest -q -m "not e2e"` → all pass.
  - `uv run pytest -q -m e2e -n 4 --dist worksteal` → all pass.
- **Feel check** with DevTools → Rendering → `prefers-reduced-motion: reduce`:
  - Hover a publication card. It must not lift or move. Its border/shadow may
    still change, ideally with a short fade.
  - Toggle the theme. The sun/moon icon must not rotate or scale; it should swap
    with a short opacity change. The page must not animate layout.
  - Open the cite modal. It may fade in but must not translate or scale in. It
    closes atomically.
  - Open the mobile drawer. It must open/close instantly, not slide.
  - Open an MCP accordion. It must snap, not grow.
  - Scroll to a `.reveal` section. Content must be visible immediately with no
    upward movement.
  - Press a button. There must be no scale movement, but colour/opacity feedback
    should remain.
- **Done when**: the global `transition-duration: 0.001ms` is gone, movement is
  removed under reduce, and colour/opacity feedback still works.
