# Daykeeper workspace UI

- One stylesheet, `src/app.css`, ported from the approved screen designs.
- Colours: midnight navy background, violet `#8B5CF6` / indigo actions, cyan `#22D3EE` for live states. Type: Inter.
- `components/Shell.tsx` holds the sidebar, top bar and status footer. Each page renders its own `<main>` and optional `<aside>`.
- Shared pieces live in `components/ui.tsx` (icons, boxes, stat cards, dialogs).
