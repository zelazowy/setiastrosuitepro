## Hold Space to compare in tool previews

Click the preview (or Tab to it) and hold **Space** to see the original; release to return to the result. Losing focus, deactivating or closing the window also releases. Before and After share zoom, pan and display stretch, and a render that finishes during the hold shows on release. Display only: Apply uses the processed result.

**Tools**

- New: Curves, Statistical Stretch, Star Stretch, Histogram Transform, GHS, Pedestal Removal, ADBE, Selective Color, Selective Luminance, Halo-B-Gon, Morphology, WaveScale HDR, WaveScale Dark Enhancer, Texture and Clarity, FX, Perfect Palette Picker, Star Spikes, AstroSpike (spikes hidden) and the Layers preview (whole view; not while transforming, where Space+drag pans). Mask overlays and region outlines are hidden while held.
- Now scoped to the preview, through the same helper: CLAHE, Convolution, Multiscale Decomposition, Banding Blaster, Recombine Luminance; their toolbar mode returns on release.
- Not changed: Background Neutralization (no preview); Clone Stamp, Blemish Blaster, Survey Gradient (Space+drag pans); Cosmetic Correction, SatChroma (already show Before/After); Continuum Subtraction, NB Normalization, NB Integration, NB to RGB Stars, Add Stars, Image Combine (several sources); Frequency Separation (shows layers); Signature Insert, Crop (placement); Pixel Math (formula result, not an edit).

**Compatibility**

- Space now compares only when the preview has focus. Before, the five tools that already had it also compared when a focused slider ignored Space. Clicking the preview focuses it and still pans, draws or samples.
- Space with modifiers, in text/numeric fields and on buttons/checkboxes works as before. Hold to compare buttons are unchanged.

**Possible follow-up (needs a maintainer decision):** compare from anywhere in the tool window except text/numeric fields and combo boxes. Left out because Space would no longer press focused buttons or toggle checkboxes.

**Adding it to a tool** (see the `hold_preview.py` docstring)

```python
from setiastro.saspro.widgets.hold_preview import CachedComparison, compare_hint

self._comparison = CachedComparison(
    self, self.view, lambda: to_qimage(self._source), item=self.pix,
    source_key=lambda: (self._source,))
self._comparison.show(result_pixmap)          # instead of self.pix.setPixmap(...)
self.view.setToolTip(compare_hint(self.tr("Drag to pan.")))  # adds "Hold Space to compare."
```

Renderers that draw the pair themselves use `HoldPreview(tool, preview, show_before, can_compare)`, check `.held` when redrawing and call `release()` before replacing the source.

Implemented with OpenAI Codex; reviewed and completed with Claude Code.
