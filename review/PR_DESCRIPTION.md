## Hold Space to compare in tool previews

Click the image preview (or Tab to it) and hold **Space** to see the original. Release Space to return to the current result. Moving focus away, deactivating the window, or closing the tool also restores the result, so the original can never stay stuck on screen. Before and After share the same zoom, pan and display stretch; for tools with a comparison toolbar the selected mode (After, Split, Side by side) comes back on release. A preview render that finishes while Space is held becomes the new After and shows on release. The comparison is display-only: Apply still uses the processed result.

**Tools**

- New: Curves, Statistical Stretch, Automatic (Dynamic) Background Extraction (ADBE). ADBE compares the corrected preview with the original through the same autostretch LUT; the background-model preview is not compared.
- Scoped to the preview: CLAHE, Convolution / Deconvolution, Multiscale Decomposition, Banding Blaster and Recombine Luminance already had Space comparison. It now goes through the same helper.
- Not changed: Background Neutralization (no processed preview before Apply), Clone Stamp and Blemish Blaster (keep Space + drag panning).

**Compatibility**

- In the tools that already had it, Space used to compare whenever the focused control ignored it (for example a slider). It now needs the preview to have focus. Clicking the preview gives it focus, and that click still pans, draws or samples as before.
- Space with a modifier, Space in text and numeric fields, and Space on focused buttons and checkboxes keep their normal behavior.
- The Hold to compare buttons are unchanged.

**Using it in another renderer**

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

Call `self._comparison.release()` before replacing the source image, and check `self._comparison.held` in the renderer's normal redraw path so zoom changes while Space is held keep showing the original.

Implemented with OpenAI Codex; reviewed and completed with Claude Code.
