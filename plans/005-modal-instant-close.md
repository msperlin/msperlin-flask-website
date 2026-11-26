# 005 — Close the cite modal atomically

- **Status**: DONE
- **Commit**: c1640ae
- **Severity**: MEDIUM
- **Category**: Interruptibility, accessibility
- **Estimated scope**: 1 file, 3 lines in `static/css/style.css`

## Problem

The cite modal keeps its `display` transition alive with `allow-discrete`, so it
stays rendered and click-catching for 200ms after the class is removed:

```css
/* static/css/style.css:1244-1257 — current */
.modal {
    display: none;
    position: fixed;
    inset: 0;
    z-index: 2000;
    overflow: auto;
    background: rgba(10, 15, 28, 0.55);
    backdrop-filter: blur(3px);
    opacity: 0;
    transition-property: opacity, display;
    transition-duration: var(--dur-ui);
    transition-timing-function: var(--ease-out);
    transition-behavior: allow-discrete;
}
```

The close handler restores the page immediately:

```js
// static/js/main.js:574-586 — current
function closeCiteModal() {
    var modal = document.getElementById('citeModal');
    if (!modal || !modal.classList.contains('is-open')) { return false; }

    modal.classList.remove('is-open');
    document.body.classList.remove('modal-open');
    setPageInert(false);
    if (citeTrigger && typeof citeTrigger.focus === 'function') {
        citeTrigger.focus();
    }
    citeTrigger = null;
    return true;
}
```

For the 200ms exit, `main`, `header`, `footer` are no longer inert and focus is
already on the trigger, but the full-screen overlay is still displayed and can
still receive clicks. Keyboard focus sits behind a visible dialog during the
exit.

## Target

Take the documented instant-close path: remove `display` from the modal's
transition and remove `allow-discrete`. The modal still fades/scales **in** via
the existing `@starting-style` blocks. Closing becomes atomic, so the existing
JS focus/inert timing is safe with no JS change.

```css
/* static/css/style.css:1244-1257 — target */
.modal {
    display: none;
    position: fixed;
    inset: 0;
    z-index: 2000;
    overflow: auto;
    background: rgba(10, 15, 28, 0.55);
    backdrop-filter: blur(3px);
    opacity: 0;
    transition-property: opacity;
    transition-duration: var(--dur-ui);
    transition-timing-function: var(--ease-out);
}
```

Leave the entrance intact:

```css
/* static/css/style.css:1259-1294 — keep unchanged */
.modal.is-open {
    display: block;
    opacity: 1;
}

@starting-style {
    .modal.is-open {
        opacity: 0;
    }
}

.modal-content {
    /* ... */
    opacity: 0;
    transform: translateY(10px) scale(0.97);
    transition: opacity var(--dur-ui) var(--ease-out), transform 0.22s var(--ease-out);
}

.modal.is-open .modal-content {
    opacity: 1;
    transform: none;
}

@starting-style {
    .modal.is-open .modal-content {
        opacity: 0;
        transform: translateY(10px) scale(0.97);
    }
}
```

## Repo conventions to follow

- Motion tokens are `--dur-ui` (200ms) and `--ease-out`
  (`static/css/style.css:67-76`).
- The modal is exempt from trigger-origin rules because it is centered; do not
  add a transform origin.
- Reduced motion is handled by plan 003. If plan 003 is applied first, its
  reduce block already removes transform/position transitions; this plan only
  changes the normal close path, so the two are compatible.

## Steps

1. In `.modal` at `static/css/style.css:1253`, change
   `transition-property: opacity, display;` to `transition-property: opacity;`.
2. Delete `transition-behavior: allow-discrete;` at line 1256.
3. Do not change `.modal.is-open`, `@starting-style`, `.modal-content`, or the
   close/open JS.
4. Confirm the modal still animates in: `display` flips to `block` immediately,
   then opacity and content motion run from `@starting-style`.

## Boundaries

- Only edit the `.modal` rule in `static/css/style.css`.
- Do NOT edit `static/js/main.js`, `openCiteModal`, `closeCiteModal`, the focus
  trap, or `setPageInert`.
- Do NOT remove the `@starting-style` blocks or the `.modal-content` transition;
  they are the entrance.
- Do NOT add a closing class or a transitionend listener. This plan deliberately
  chooses the instant-close path.
- Do NOT change the backdrop colour or blur.

## Verification

- **Mechanical**:
  - `uv run pytest -q -m "not e2e"` → all pass.
  - `uv run pytest -q -m e2e -n 4 --dist worksteal -k "cite_modal"` → pass.
- **Feel check**:
  - Open a cite modal on `/publications`. It must still fade/scale in.
  - Close with the × button, Escape, and a backdrop click. The modal must
    disappear in the same frame; there must be no 200ms window where the overlay
    is visible but the page is interactive.
  - Open the modal with the keyboard, close it, and immediately press Tab. Focus
    must be on the trigger, not inside a hidden dialog.
  - Repeat with `prefers-reduced-motion: reduce`. The entrance may be a pure fade
    (plan 003) and the close is instant.
- **Done when**: `.modal` transitions only `opacity`, has no
  `allow-discrete`, the entrance still animates, and close is atomic.
