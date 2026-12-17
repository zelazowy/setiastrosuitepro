## Hold Space to compare from anywhere in the tool, with an "Original" badge

Follow-up to the hold-Space comparison: Space now compares wherever the focus is in the tool's window, not only when the preview has focus. A small "Original" badge marks the preview while Space is held. Both changes are in `widgets/hold_preview.py`, so every tool that uses `HoldPreview` or `CachedComparison` gets them; no tool code changes except one line in Curves.

**Behaviour**

- Hold Space with the focus on any control of the tool (button, check box, slider, spin box, combo box, layer table, preview) to see the original; release to return to the result.
- Space no longer clicks a button, toggles a check box or table check box, or opens a combo box that got the focus by mouse in these tools.
- Keyboard users keep Space on buttons, check boxes, lists and combo boxes they moved to with Tab or Shift+Tab. Qt marks this with `WA_KeyboardFocusChange`, the same flag that draws the focus frame, and clears it on the next mouse focus change. Sliders and spin boxes have no Space action, so they compare however they got the focus.
- Fields that take typed text keep Space: line edits without a numeric validator, text edits, editable combo boxes, and cell editors. Today no comparison tool has such a field in its own window. Numeric fields (spin boxes, `QLineEdit` with `QIntValidator`/`QDoubleValidator`, e.g. Convolution and `CustomSpinBox`) reject a space, so they compare.
- Dialogs opened from a tool (e.g. "Save Curves Preset") and other windows are outside the scope; Space works there as before.
- On the preview itself, Space still reaches the preview while there is nothing to compare, so Layers keeps Space+drag panning while transforming.
- The hold follows the key: moving the focus during the hold keeps the original until Space is released. Deactivating, hiding or closing the tool still releases.
- The detached Curves editor panel is in scope, like the zoom shortcuts (`watch_controls`).
- The badge sits in the top-left corner of the visible preview area, ignores the mouse and takes no focus. Its text is translated (context `HoldPreview`, source "Original"); the twelve translation files get the word each language already uses for "Original".

**Implementation**

As in Mask Creation's Space+drag, the key is filtered at the application level, because key events go to the focused control and a focused button takes Space as a click. The filter is installed only while the tool is shown. The scope follows the focused widget, not `isActiveWindow()`, because macOS tool windows share activation with the main window. `ShortcutOverride` is accepted, so a Space shortcut elsewhere does not fire while the focus is in the tool.

**Compatibility (needs a maintainer decision)**

After clicking a button or check box with the mouse, Space compares instead of pressing it again; after Tab it presses it as before. In Multiscale Decomposition, Space toggles a layer's check box only when the table was reached with Tab. Space is taken in the tool's controls even while there is nothing to compare (e.g. GHS with Preview off), so holding Space never clicks a focused button such as Apply by surprise.

Tested locally on macOS with Qt event tests at 100% and 200% scaling (all comparison tools, every focusable button in Curves, combo, numeric and text fields, child dialog, second tool, detached panel, hide/show, main-window Space shortcuts, Tab+Space on buttons, check boxes and tables, mouse-focused and Tab-focused sliders, translated badge) and a packaged-app check.

Implemented with Claude Code.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
