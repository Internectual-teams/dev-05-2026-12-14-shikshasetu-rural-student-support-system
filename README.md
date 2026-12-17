# ShikshaSetu — Core UI (Sprint 4: Code Review, Testing & UI Polish)

An offline-capable dashboard prototype for rural education coordinators. This frontend demonstrates student-record views, local search/filter/sort/pagination, empty and error states, and a non-connected assistant preview. It does not call a live backend, ML model, or RAG service.

## Requirements

- Node.js 18 or later (only for running the automated tests)
- A modern browser
- VS Code Live Server or another local static HTTP server

No third-party runtime packages, CDN assets, build tools, or internet connection are required to view the dashboard.

## Open the UI

1. Extract the project ZIP.
2. Open the extracted `s3review` folder in VS Code.
3. Start `index.html` with Live Server (or serve the folder using any static HTTP server).
4. Open the local URL in your browser.
5. The default dashboard intentionally shows empty states. Add `?demo=1` to the URL to load six fictional sample records.
6. Add `?demo=error` to preview the mock API error state.

Example URLs:

- `http://127.0.0.1:5500/index.html`
- `http://127.0.0.1:5500/index.html?demo=1`
- `http://127.0.0.1:5500/index.html?demo=error`

Use an HTTP server rather than opening the file directly with `file://` so browser script loading behaves consistently.

## Project structure

| File | Purpose |
|---|---|
| `index.html` | Dashboard structure, navigation, student panel, and assistant preview. |
| `styles.css` | Layout, responsive breakpoints, theme styles, focus states, reduced-motion support, and print styling. |
| `tokens.css` | Shared colour and design tokens. |
| `app.js` | Main navigation, mobile menu, sidebar collapse, theme toggle, keyboard shortcuts, print action, and assistant prompt prefill. |
| `student-search.js` | Pure student-data utilities: normalization, duplicate handling, indexes, searching, filtering, sorting, pagination, and summaries. |
| `students-mock-api.js` | Offline mock records with configurable delay and simulated failures. |
| `students-controller.js` | Connects student data operations to UI events and maintains view state. |
| `students-view.js` | Validates DOM references and renders student rows, summaries, filters, pagination, and status/empty/error states. |
| `*.test.js` | Automated tests for data logic, mock API, controller, view, and UI integration checks. |

## Run automated tests

From the project folder, run:

```bash
npm test
```

The test suite uses Node.js's built-in test runner; no `npm install` is required. Tests cover duplicate IDs, search and filter combinations, sorting, pagination, empty values, mock API failures, missing DOM references, view validation, and basic HTML/CSS integration checks.

## Manual UI review checklist

- [ ] Open the default URL and confirm the student table and dashboard metrics show clear empty states (not fabricated production records).
- [ ] Open `?demo=1`; confirm records, summaries, filters, sorting, and pagination update.
- [ ] Try a search with no matches; confirm a helpful empty result appears and clearing search restores the list.
- [ ] Open `?demo=error`; confirm the error state is visible and the page remains usable.
- [ ] Use the navigation items and the dashboard's in-page links.
- [ ] Test the mobile menu, sidebar toggle, theme toggle, and assistant prompt suggestions.
- [ ] Resize to tablet/mobile widths; check that content does not overflow horizontally.
- [ ] Navigate with the keyboard; check visible focus and the skip link.
- [ ] Toggle reduced-motion in the operating system/browser and confirm motion is reduced.
- [ ] Use the Export report action and confirm the print layout opens.

## Review notes and limitations

- Student demo records are fictional and only load when `?demo=1` is explicitly added.
- The mock API is for local UI testing; it is not a production data source.
- Assistant suggestions only prefill the input. No AI/RAG request is sent.
- ML predictions and backend integration are outside this Core UI ticket's scope.
- Keep changes within `core_ui`; do not replace unrelated team modules.
