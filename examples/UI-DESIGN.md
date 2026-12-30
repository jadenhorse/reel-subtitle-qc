# v0.5 visual verification

- Art direction: graphite canvas, subtle separated navigation rail, lavender primary action/selection, teal normal coverage, amber review, coral blocker. Native text, SVG outline icons, no raster mockup or fake charts in the runtime.
- Compared the desktop concept to the 1672 × 941 live rendered semantic workbench: fixed sidebar and active navigation, title and subtitle rhythm, five concise input controls, connected four-metric band, table column hierarchy, row risk markers, and anchored footer. Adjusted native spacing, title/button scale and narrower-laptop density to match.
- Intentional differences from the visual concept: demo inputs are identified as synthetic instead of showing an invented OS path, the existing “无信号” filter is retained, export exposes HTML/JSON choices, and true scan coverage / rules status remain disclosed.
- Desktop verified at 1672 × 941 and 1280 × 720. At 390 px the page no longer overflows; only the results table scrolls horizontally.
- In-app browser ran the actual local MiniLM demo and reported no console errors or warnings. Independent headless Chrome regression exercised actual directory/contract/receipt pickers, filter tabs, exports, single-batch rules and effective redelivery. All 118 tests (including real model) pass.
- [Actual desktop workbench](workbench-v05.png) contains only fictional input and real local model outputs. The algorithms and pinned model are unchanged from v0.4.
