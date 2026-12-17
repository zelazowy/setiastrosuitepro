# Put the preview zoom bar under the image in every tool

## What changes

The zoom bar (−, +, 100%, Fit, scale) was in a different place in each tool.
Before this change, an offscreen audit of the 64 tools that have one found:

- about 16 with the bar directly under the image;
- about 22 with the bar above the image, often in a toolbar between other buttons;
- several in the controls column, or under the controls instead of the image
  (WaveScale HDR: 171 px below the image, under the HDR sliders; Selective Color:
  in the row above the preview).

Now the bar always sits directly under the preview and lines up with its
left edge, as it already did in Curves, Statistical Stretch, CLAHE, FX and
Texture and Clarity. The eye finds it in the same place in every tool, and it
never pushes other controls around.

- `PreviewZoomBar.under(host, viewport, **callbacks)` creates the bar and
  places it with `place_under(area)`. In a vertical layout the bar goes right
  after the preview. In a row, grid, splitter or stack, a column holding the
  preview and the bar takes the preview's place, keeping its stretch.
- `preview_area(viewport)` finds the widget that shows the image: the scroll
  area or view, or an outer scroll area that wraps it.
- Rows and group boxes that only held the zoom bar are removed. Clone Stamp,
  WaveScale Dark Enhancer and Signature Insert lose an empty "Zoom" box.
  Blemish Blaster keeps its hint text.
- Frequency Separation has one bar for both previews, so it sits under the pair.
- Live Stacking and WIMI place the bar under their view; ABE and Survey
  Gradient move it out of the toolbar.

No zoom behaviour changes: the same callbacks, shortcuts and gestures.

## How it was tested

- `tests/test_zoom_bar_placement.py` finds every class that creates a zoom
  bar (by parsing the source) and opens each in its own offscreen process.
  It checks that the bar is visible, is below the preview with a gap of at most
  the layout spacing, and has the same left edge. Four tools show no preview
  until the user loads something; for them the test checks that the bar is
  hidden as well.
- `tests/test_place_under.py` covers each parent kind: vertical layout, row,
  grid, splitter, stacked widget, outer scroll area, and the error when the
  preview is not in a layout.
- 73 passed at 100% and 200% display scaling (macOS, offscreen); CI runs on
  macOS, Windows and Linux.
- Screenshots of ABE, Blemish Blaster, Frequency Separation, GHS,
  Selective Color, Signature Insert, Survey Gradient and WaveScale HDR checked by eye.
