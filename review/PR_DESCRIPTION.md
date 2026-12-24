## Put the action buttons in the same place in every tool

Each tool had its own place and order for Apply, Preview, Reset and Close: top bar, controls column, under the preview, several rows. Now every image tool has one bar along the bottom of its window, below any scrolling settings, in the same order on every OS:

`[preset grip] [?] [Reset] [Undo] … [other ways to apply] [Cancel / Close] [Preview] [Apply]`

Apply (or Run, Calibrate, …) is always in the bottom-right corner and is the only button filled with the theme's selection colour, so Cancel is not clicked by accident.

- New `widgets/action_bar.py`: a tool makes its own buttons and calls `ActionBar.dock(self, apply=…, preview=…, cancel=…, reset=…, help=…, grip=…)`. 62 tools use it.
- The bar holds only controls of the window. Buttons that belong to the tool moved next to what they act on, in 17 tools: Export Mask to the mask settings, Clear Inputs under the inputs, Find Background, Clear Box and Autostretch beside the zoom buttons (`PreviewZoomBar.add_tools`). Crop needed 1323 px in Ukrainian and now opens at 1100 px in every language checked.
- Labels come from the existing `common_tr.Buttons`. The main button is Apply where it said OK, Push, Accept or Affix Inserts; tools that do long jobs keep Run, Start, Execute and so on. The button that stops a running job says Stop.
- Cancel means that Apply closes the window as well. Where the window stays open after Apply (20 tools: Curves, GHS, Levels, CLAHE, Selective Color, …) the button says Close, and closing (button, title bar or Esc) asks first when something was changed since the last Apply. No question when nothing changed. `widgets/unapplied.py`; a tool passes `settings=` and calls `applied()`.
- Enter in a number field no longer applies a tool. Space still presses the focused button. OK / Cancel dialogs keep Enter.
- `widgets/dialog_buttons.py`: OK / Cancel boxes (preset dialogs and others) show Cancel, then OK in the corner, on every OS, with OK filled. Message boxes keep the platform's order.
- Tools with an image preview open at 90% of the screen, up to 1400 x 900 (`widgets/window_size.py`), so the preview is no longer a narrow strip beside the controls. A remembered window size still wins; the main window used to overwrite it for Levels, CLAHE, Image Combine and others by resizing the tool after creating it. Tools without a preview keep their size.
- The in-app help uses the new labels.

What each button does, and whether a tool closes after Apply, is unchanged. The Stacking Suite, WIMI, WIMS, Planetary and Live Stacking windows keep their own button rows; only their small OK / Cancel dialogs follow the new order.

**Tested:** window and preview size of the 41 tools with a preview, and that a size the user chose is kept; opened all 62 tools offscreen at 100% and 200% scaling and checked that the bar spans the bottom, Apply is in the corner, labels fit and Enter presses nothing; closing with and without unapplied changes in the 20 tools that stay open; more than 50 OK / Cancel dialogs were checked before and after.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
