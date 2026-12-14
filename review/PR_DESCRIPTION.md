## Hold Space to compare in tool previews

Click the image preview (or Tab to it) and hold **Space** to see the original. Release Space to return to the current result. Moving focus away, deactivating the window, or closing the tool also restores the result, so the original can never stay stuck on screen. Before and After share the same zoom, pan and display stretch; for tools with a comparison toolbar the selected mode (After, Split, Side by side) comes back on release. A preview render that finishes while Space is held becomes the new After and shows on release. The comparison is display-only: Apply still uses the processed result.

**Tools**

- New: Curves, Statistical Stretch, Star Stretch, Histogram Transform, GHS, Pedestal Removal, Automatic (Dynamic) Background Extraction (ADBE), Selective Color, Selective Luminance, Halo-B-Gon, Morphology, WaveScale HDR, WaveScale Dark Enhancer, Texture and Clarity, FX, Perfect Palette Picker (Adjust Palette), Star Spikes, AstroSpike and the Layers preview. Each shows the original the shown result was computed from, through the same display stretch setting, so it looks exactly as the preview did before processing; AstroSpike hides the spikes, the Layers preview shows Before across the whole split view (not while transforming a layer, where Space+drag pans), and mask overlays and region outlines are hidden while Space is held.
- Scoped to the preview: CLAHE, Convolution / Deconvolution, Multiscale Decomposition, Banding Blaster and Recombine Luminance already had Space comparison. It now goes through the same helper.
- Not changed: Background Neutralization (no processed preview before Apply); Clone Stamp and Blemish Blaster (Space + drag pans); Cosmetic Correction (already shows Before and After side by side); Continuum Subtraction, Narrowband Normalization, Narrowband Integration, NB to RGB Stars, Add Stars and Image Combine (the result combines several source images, so there is no single original); Frequency Separation (shows the LF and HF layers, not a result); Signature Insert and Crop (placement tools); Survey Gradient (Space + drag pans); SatChroma (its split view already shows Before and After); Pixel Math (the preview is the result of a formula, not an edit of the open image).

**Compatibility**

- In the tools that already had it, Space used to compare whenever the focused control ignored it (for example a slider). It now needs the preview to have focus. Clicking the preview gives it focus, and that click still pans, draws or samples as before.
- Space with a modifier, Space in text and numeric fields, and Space on focused buttons and checkboxes keep their normal behavior.
- The Hold to compare buttons are unchanged.

**Possible follow-up (needs a maintainer decision)**

Space could compare from anywhere in the tool window, not only from the focused preview, and skip only text and numeric fields and combo boxes. Before this PR, the tools with a comparison toolbar did something similar when a slider had focus. It is not included because it would stop Space from pressing a focused button or toggling a focused checkbox, which is a behavior change.

**Using it in another renderer**

Renderers that draw one result image use `CachedComparison`:

```python
from setiastro.saspro.widgets.hold_preview import CachedComparison

self._comparison = CachedComparison(
    self, self.view, lambda: to_qimage(self._source), item=self.pix,
    source_key=lambda: (self._source,))
self._comparison.show(result_pixmap)   # instead of self.pix.setPixmap(...)
```

Renderers that redraw themselves use `HoldPreview` directly:

```python
from setiastro.saspro.widgets.hold_preview import HoldPreview

self._comparison = HoldPreview(
    self, self.view,                  # tool window, focusable preview
    self._show_before,                # redraw(before: bool) at the current zoom/pan
    lambda: self._before_pm is not None,  # a matching original exists
)

def _show_before(self, before):
    self.item.setPixmap(self._before_pm if before else self._after_pm)
```

Call `self._comparison.release()` before replacing the source image, and check `self._comparison.held` in the renderer's normal redraw path so zoom changes while Space is held keep showing the original. Wrap the preview's tooltip in `compare_hint(...)` so it ends with a translated "Hold Space to compare."; the existing tooltip strings, and their translations, stay unchanged.

Implemented with OpenAI Codex; reviewed and completed with Claude Code.
