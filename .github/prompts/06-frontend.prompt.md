---
mode: agent
description: Step 6, accessible single-page UI that renders the plan
---

Read [copilot-instructions](../copilot-instructions.md),
[frontend rules](../instructions/frontend.instructions.md) and the Schemas section of
[ARCHITECTURE](../../docs/ARCHITECTURE.md).

Build `static/index.html`, `static/style.css` and `static/app.js` (no build step, no libraries).

Form: city (text), household checkboxes (children, elderly, pregnancy, respiratory or heart
condition, labelled optional), commute mode, cooking fuel, winter heating, budget (selects),
has purifier and outdoor exercise (checkboxes), submit button. Short helper text explaining
why each group is asked, and that nothing is stored.

Results (rendered from `PlanResponse`, `aria-live="polite"`):
1. Air card: AQI number, band name in text, icon, risk label, data time and source.
2. Static alerts (`role="alert"`), then the best and worst time windows (or a note that the
   air is steady today).
3. Three sections: Daily routine, Indoor air, Sustainable alternatives. Each item shows
   title, text, slot, an impact chip with text ("Impact: High") and scope, the impact
   explanation, and a "Why this advice?" `<details>` with `why_this_advice`.
4. Disclaimer and data attribution footer.

Requirements:
- Use `textContent` or `createElement` only. No `innerHTML`, no inline scripts or handlers.
- Loading state with `aria-busy`, friendly error messages from the API error shape.
- Move focus to the results heading after render.
- Mobile-first, 320px minimum, 4.5:1 contrast, visible focus, 44px targets,
  `prefers-reduced-motion` and `prefers-color-scheme` respected.
- Keep JS in small named render functions. Keep each file reasonably short.

Done when: the page works with keyboard only, in a screen-reader-friendly order, and renders
a full plan from the live API.
