## Put the preview zoom bar under the image in every tool

The zoom bar used to be in a different place in each tool: above the image, in a toolbar, in the controls column, or below the controls (WaveScale HDR). Now it always sits directly under the preview, aligned with its left edge, as in Curves, Statistical Stretch, CLAHE and FX already.

- New `PreviewZoomBar.under(host, viewport, **callbacks)` places the bar in the preview's layout slot. In a row, grid, splitter or stack it wraps the preview and the bar in a column that takes the preview's place. `insert()` is unchanged.
- All tools use `under()`. Rows and group boxes that held only the zoom bar are removed (empty "Zoom" boxes in Clone Stamp, WaveScale Dark Enhancer and Signature Insert).
- Frequency Separation has one bar under both previews.
- Zoom behaviour, shortcuts and gestures are unchanged.

**Tested:** opened every tool with a zoom bar (64) offscreen and checked that the bar sits directly under the preview and shares its left edge, at 100% and 200% scaling, on macOS (locally) and on Windows and Linux (CI). Unit tests cover `place_under` in each parent type. A packaged macOS build was checked by hand.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
