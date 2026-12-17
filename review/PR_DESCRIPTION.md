## Hold Space to compare from anywhere in the tool, with an "Original" badge

Follow-up to the hold-Space comparison. Space now shows the original wherever the focus is in the tool's window, not only when the preview has focus. While Space is held, a small "Original" badge marks the preview. Both changes are in `widgets/hold_preview.py`, so every tool that uses `HoldPreview` or `CachedComparison` gets them; Curves needs one extra line for its detached panel.

- After a mouse click on a button, check box or combo box, Space compares instead of pressing it, so it never clicks Apply by surprise. Sliders and spin boxes always compare.
- Keyboard users keep Space on buttons, check boxes, lists and combo boxes they reached with Tab. This uses Qt's `WA_KeyboardFocusChange`, the flag that draws the focus frame.
- Text fields keep Space for typing. Numeric fields reject a space, so they compare.
- Dialogs opened from a tool, and other windows, are outside the scope.
- The key is filtered at the application level only while the tool is shown, as in Mask Creation's Space+drag.
- The badge text is translated (context `HoldPreview`). Each of the 12 translation files gets the word it already uses for "Original".

**Needs your call:** in a tool's controls, Space is taken even when there is nothing to compare yet (e.g. GHS with Preview off), so it does nothing there instead of pressing the focused control.

**Tested:** Qt event tests for all comparison tools at 100% and 200% scaling, on macOS (locally) and on Windows and Linux (CI). They cover buttons, Tab+Space, sliders, combo, numeric and text fields, child dialogs, a second tool, the detached Curves panel, main-window Space shortcuts and the translated badge. A packaged macOS build was checked by hand.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
