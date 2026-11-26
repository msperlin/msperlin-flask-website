# 004 — Gate hover lifts and align card hover timing

- **Status**: DONE
- **Commit**: c1640ae
- **Severity**: MEDIUM
- **Category**: Accessibility, physicality, cohesion
- **Estimated scope**: 1 file, ~60 lines in `static/css/style.css`

## Problem

The card/stat/service/search-result lifts are ungated for touch and reduced
motion. A tap on a touch device fires a false `:hover` and can leave a card
lifted. The image zoom is already gated correctly, which makes the
inconsistency visible in the same component.

```css
/* static/css/style.css:596-609 — current */
.item-card {
    /* ... */
    transition: transform 0.25s var(--ease), box-shadow 0.25s var(--ease), border-color 0.25s var(--ease);
}

.item-card:hover {
    transform: translateY(-3px);
    box-shadow: var(--shadow);
    border-color: var(--accent-2);
}
```

```css
/* static/css/style.css:696-716 — current */
.card {
    /* ... */
    transition: transform 0.25s var(--ease), box-shadow 0.25s var(--ease);
}

.card:hover {
    transform: translateY(-3px);
    box-shadow: var(--shadow);
}

.card img {
    border-radius: 8px;
    margin-bottom: 10px;
    border: 1px solid var(--border);
    transition: transform 300ms var(--ease-out);
}
```

The same pattern exists at:
- `.cta-button` `static/css/style.css:848-863`
- `.stat-card` `static/css/style.css:901-919`
- `.service-card` `static/css/style.css:1159-1172`
- `.search-result` `static/css/style.css:1750-1765`

The cover zoom is correctly gated at `static/css/style.css:663-670`:

```css
@media (hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference) {
    .item-card:hover .publication-image img,
    .item-card:hover .book-image img,
    .card:hover img {
        transform: scale(1.02);
        box-shadow: var(--shadow);
    }
}
```

Two timing inconsistencies follow from the same gesture:
- Card lift: `250ms var(--ease)`; cover zoom: `300ms var(--ease-out)`.
- `.card:hover img` adds a `box-shadow` that `.card img` does not transition, so
  the shadow pops while the image scales.

## Target

Keep colour/shadow feedback on all devices. Move only the `transform` part into
the existing hover + fine-pointer + reduced-motion gate. Align all hover motion
to `var(--dur-ui)` (200ms) and `var(--ease-out)`.

### 1. Card lift styles

```css
/* static/css/style.css — target */
.item-card {
    /* ... */
    transition: transform var(--dur-ui) var(--ease-out), box-shadow var(--dur-ui) var(--ease-out),
        border-color var(--dur-ui) var(--ease-out);
}

.item-card:hover {
    box-shadow: var(--shadow);
    border-color: var(--accent-2);
}
```

```css
/* static/css/style.css — target */
.card {
    /* ... */
    transition: transform var(--dur-ui) var(--ease-out), box-shadow var(--dur-ui) var(--ease-out);
}

.card:hover {
    box-shadow: var(--shadow);
}

.card img {
    border-radius: 8px;
    margin-bottom: 10px;
    border: 1px solid var(--border);
    transition: transform var(--dur-ui) var(--ease-out), box-shadow var(--dur-ui) var(--ease-out);
}
```

```css
/* static/css/style.css:848-863 — target */
.cta-button {
    /* ... */
    transition: transform var(--dur-ui) var(--ease-out), box-shadow var(--dur-ui) var(--ease-out),
        background-color var(--dur-ui) var(--ease-out);
}

.cta-button:hover {
    background: var(--accent-2);
    text-decoration: none;
    box-shadow: var(--shadow);
}
```

```css
/* static/css/style.css:901-919 — target */
.stat-card {
    /* ... */
    transition: transform var(--dur-ui) var(--ease-out), box-shadow var(--dur-ui) var(--ease-out),
        border-color var(--dur-ui) var(--ease-out);
}

.stat-card:hover {
    box-shadow: var(--shadow);
    border-color: var(--accent-2);
}
```

```css
/* static/css/style.css:1159-1172 — target */
.service-card {
    /* ... */
    transition: transform var(--dur-ui) var(--ease-out), box-shadow var(--dur-ui) var(--ease-out);
}

.service-card:hover {
    box-shadow: var(--shadow);
}
```

```css
/* static/css/style.css:1750-1765 — target */
.search-result {
    /* ... */
    transition: border-color var(--dur-ui) var(--ease-out), transform var(--dur-ui) var(--ease-out);
}

.search-result:hover {
    border-color: var(--accent-2);
    text-decoration: none;
}
```

### 2. Cover zoom timing

```css
/* static/css/style.css:649-656 — target */
.publication-image img {
    width: 150px;
    height: auto;
    border-radius: 8px;
    border: 1px solid var(--border);
    box-shadow: var(--shadow-sm);
    transition: transform var(--dur-ui) var(--ease-out), box-shadow var(--dur-ui) var(--ease-out);
}
```

### 3. The single gated movement block

Add this after the `.search-result:hover` rule (around line 1765). It is later in
the cascade than every rule it touches, so no `!important` is needed.

```css
@media (hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference) {
    .item-card:hover,
    .card:hover,
    .stat-card:hover,
    .service-card:hover {
        transform: translateY(-3px);
    }

    .cta-button:hover,
    .search-result:hover {
        transform: translateY(-2px);
    }
}
```

Do not repeat the cover zoom here; it already lives in the media block at
`static/css/style.css:663-670`.

### 4. Amendment: free `transform` from the reveal

Execution review found that most cards also carry `.reveal`. The later,
higher-specificity `.js .reveal.is-visible { transform: none; }` overrides the
gated hover transform, so a revealed card never lifts. The `.js .reveal`
transition also wins the `transition` shorthand, forcing the hover lift to
550ms. Move the reveal displacement to the individual `translate` property and
use a one-shot reveal animation; leave `transform` free for hover.

```css
/* static/css/style.css:1380-1402 — target */
.reveal {
    opacity: 1;
    translate: none;
    transform: none;
}

.js .reveal {
    opacity: 0;
    translate: 0 16px;
}

.js .hero.reveal {
    translate: none;
}

.js .reveal.is-visible {
    animation: reveal-in 0.55s var(--ease-out) var(--reveal-delay, 0ms) both;
}

.js .hero.reveal.is-visible {
    animation-name: hero-fade-in;
    animation-duration: 0.4s;
    animation-delay: 0ms;
}

@keyframes reveal-in {
    from {
        opacity: 0;
        translate: 0 16px;
    }

    to {
        opacity: 1;
        translate: none;
    }
}

@keyframes hero-fade-in {
    from {
        opacity: 0;
    }

    to {
        opacity: 1;
    }
}
```

Update the print fallback at `static/css/style.css:1975-1978` and the reduced
block at `:2258-2262` to reset `translate` too:

```css
/* print */
.js .reveal {
    opacity: 1 !important;
    translate: none !important;
    transform: none !important;
}

/* reduced motion */
.js .reveal {
    opacity: 1;
    translate: none;
    transform: none;
    transition: none;
}
```

This is the only way the 200ms hover transition can win: the reveal no longer
sets `transform` at all. The reveal animation still respects
`--reveal-delay` and is made instant by the existing global
`animation-duration: 0.001ms !important` under reduced motion.

## Repo conventions to follow

- The image zoom already uses the exact query
  `@media (hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)`
  at `static/css/style.css:663`. Use the same query, not a new one.
- Use the existing tokens `--dur-ui` (200ms) and `--ease-out`; do not hand-type
  new durations or curves.
- Press feedback uses `scale(0.97)` at `static/css/style.css:2200-2209`; do not
  change it.
- The site's card lift is intentionally subtle; keep `translateY(-3px)` for
  cards and `-2px` for the CTA/search result. Do not increase it.

## Steps

1. Edit `.item-card` transition and remove `transform` from `.item-card:hover`.
2. Edit `.card` transition, remove `transform` from `.card:hover`, and add
   `box-shadow` to `.card img`'s transition.
3. Edit `.cta-button` transition and remove `transform` from `.cta-button:hover`.
4. Edit `.stat-card` transition and remove `transform` from `.stat-card:hover`.
5. Edit `.service-card` transition and remove `transform` from `.service-card:hover`.
6. Edit `.search-result` transition and remove `transform` from `.search-result:hover`.
7. Edit `.publication-image img` to `var(--dur-ui)` / `var(--ease-out)`.
8. Add the single gated movement block after `.search-result:hover`.
9. Apply the Amendment: replace the reveal `transform` displacement with
   `translate` and a `reveal-in` animation, and add `translate: none` to the print
   and reduced-motion reveal fallbacks.
10. Search the file for `transform: translateY` inside `:hover` rules and confirm
   only the gated block and the cover zoom remain.

## Boundaries

- Only edit the listed hover rules and the new media block in
  `static/css/style.css`.
- Do NOT change markup, JS, press feedback, hover colours, shadows, or border
  colours.
- Do NOT change the existing cover-zoom media block's values or query.
- Do NOT introduce `!important` or new tokens.
- Do NOT touch focus-visible styles.

## Verification

- **Mechanical**:
  - `uv run pytest -q -m "not e2e"` → all pass.
  - `uv run pytest -q -m e2e -n 4 --dist worksteal` → all pass.
- **Feel check** with a mouse:
  - Wait for a card's reveal to finish, then hover it. It must lift the full 3px
    in 200ms; the computed `transform` must reach `translateY(-3px)`, not stay at
    `none` or take 550ms.
  - The card lift and cover zoom must start and finish together (200ms, same
    curve).
  - Reload the page. Cards must still reveal with a 16px rise and fade; the
    reveal must not be replaced by an instant appearance.
  - Hover a `Books` card with a cover. The shadow on the cover must fade with
    the scale, not pop.
  - Hover the CTA and a search result. They rise 2px, not 3px.
- **Touch / reduced motion**:
  - In DevTools, emulate a touch device and tap a card. It must not stay lifted.
  - Emulate `prefers-reduced-motion: reduce` and hover a card. It must not move;
    border/shadow feedback may still change.
- **Done when**: no ungated `:hover { transform: ... }` remains, all card hover
  motion is 200ms `--ease-out`, and touch/reduced-motion users see no movement.
