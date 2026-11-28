---
applyTo: "static/**/*"
description: Accessibility and safe-rendering rules for the AirWise frontend
---

# Frontend rules (plain HTML, CSS, vanilla JS, no build step)

## Safety
- Insert API data with `textContent` or `createElement`. Never use `innerHTML`.
- No inline scripts or inline event handlers (the Content-Security-Policy forbids them).
- No third-party scripts, fonts or CDNs. Everything is served from `static/`.

## Accessibility (WCAG 2.1 AA targets)
- One `<h1>`, then ordered headings. Use landmarks: `<header>`, `<main>`, `<footer>`.
- Form: `<fieldset>` and `<legend>` per group, every control has a visible `<label>`.
- The results container has `aria-live="polite"`. Set `aria-busy` while loading.
- After results render, move focus to the results heading (`tabindex="-1"`).
- Errors use `role="alert"` and say what to do next.
- AQI is shown as a number, a band name in text and an icon. Never colour alone.
- Text contrast at least 4.5:1. Visible `:focus-visible` outline. Touch targets at least 44px.
- Respect `prefers-reduced-motion` and `prefers-color-scheme`.
- Layout is mobile-first and works at 320px wide, with zoom to 200%.
- `<noscript>` explains that JavaScript is needed.

## UI content requirements
- Sections for: AQI and risk, best and worst time windows, daily routine, indoor air,
  sustainable alternatives, and a "Why this advice?" `<details>` per item.
- Each item shows its impact as a chip with text ("Impact: High") and its scope.
- Always show the static disclaimer and the data-source attribution.
- Use a single small JS file. Keep functions small and named by what they render.
