## Tool preview comparison

Hold Space while the image preview has focus to see the original. Release Space, move focus, or leave the tool window to restore the current result. Existing comparison toolbars restore the selected mode. A render that finishes during the hold is ready when you release. Apply still processes or commits the tool result.

- Add the shortcut to Curves, Statistical Stretch, and Automatic (Dynamic) Background Extraction (ADBE).
- Scope existing Space comparisons to the preview in CLAHE, Convolution/Deconvolution, Multiscale Decomposition, Banding Blaster, and Recombine Luminance.
- Background Neutralization compares no processed preview before Apply. The ADBE protection dialog displays its diagnostic overlay. Clone Stamp and Blemish Blaster retain Space-drag panning.

To wire another renderer, attach `HoldPreview(tool, view, show_before, can_compare)` to its image view. Let `show_before` redraw from the matching cached original or latest processed image using the same display settings. Release the hold when replacing the source.

Implemented with OpenAI Codex.
